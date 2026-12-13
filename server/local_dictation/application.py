"""Loopback-only ASGI transport. Inference never runs on the event loop."""
import asyncio
import json
import os
import threading
import time
from urllib.parse import urlsplit
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocketDisconnect
from .config import RuntimeConfig
from .sessions import AudioSession, Admission, BusyError
from .workers import run_worker, join
from .installation import supports_language
from .uploads import read_multipart
from .audio_normalization import create_normalization_endpoint
from .saved_verification import create_verification_endpoint
from language_policy import normalize_language, preferred_for_model

def error(message, status=400):
    return JSONResponse({"error":{"message":message,"type":"invalid_request_error"}},status_code=status)

class LoopbackGuard:
    def __init__(self, app):
        self.app = app
    async def __call__(self, scope, receive, send):
        headers = {k.lower():v for k,v in scope.get("headers",[])}
        host = headers.get(b"host",b"").decode("ascii",errors="replace")
        allowed = urlsplit("//"+host).hostname in ("127.0.0.1","localhost")
        if scope["type"] in ("http","websocket") and (not allowed or b"origin" in headers):
            if scope["type"] == "websocket":
                await send({"type":"websocket.close","code":1008})
            else:
                await PlainTextResponse("Loopback native clients only.",403)(scope,receive,send)
            return
        await self.app(scope,receive,send)

def create_app(config, engine, catalog=None, *, application_keys=None, speech=None, speech_models=None):
    if (speech is not None or speech_models is not None) and application_keys is None:
        raise ValueError("Speech synthesis requires an application key registry.")
    if catalog is None:
        from .catalog import Catalog
        catalog = Catalog(config)
    admission = Admission()
    admission.unavailable = False
    from .speech import speech_auto_available

    async def health(request):
        runtime=engine.status() if hasattr(engine,"status") else {}
        return JSONResponse({"service":"local-dictation","protocol_version":1,"process_id":os.getpid(),
                             "ready":not admission.unavailable and runtime.get("ready",True),"busy":admission.lock.locked(),
                             "phase":admission.kind,"max_seconds":config.max_seconds,"capabilities":{"audio_normalization":True,"vocabulary_prompt":True,
                             "application_keys":application_keys is not None,"speech":speech is not None or speech_models is not None,
                             "speech_models":speech_models is not None,
                             "speech_stream":speech_models is not None,
                             "speech_auto_language":speech_models is not None and speech_auto_available()},"runtime":runtime})

    def ready():
        return not admission.unavailable and (not hasattr(engine,"status") or engine.status().get("ready",True))

    async def models(request):
        return JSONResponse({"object":"list","data":await asyncio.to_thread(catalog.models)})

    def validate(options):
        if options.get("type") != "start" or options.get("protocol_version") != 1:
            raise ValueError("Start with protocol_version 1.")
        model = catalog.require(options.get("model",""))
        verifier = options.get("verification_model") or None
        prompt=options.get("prompt","")
        if not isinstance(prompt,str) or len(prompt)>1024:raise ValueError("Use a vocabulary hint string of at most 1024 characters.")
        live = options.get("live",True)
        if not isinstance(live,bool): raise ValueError("live must be a boolean.")
        if live and not model.get("live_supported"):
            raise ValueError("This model is available after recording; live capability has not been verified.")
        if verifier:
            verified = catalog.require(verifier)
            if not verified["runtime_tested"]:
                raise ValueError("Test this verification model with an audio file before using it.")
            if verifier == model["id"]: raise ValueError("Choose a different verification model.")
        requested=normalize_language(options.get("language","sk")) or "auto"
        preferred=preferred_for_model(model["languages"],options.get("preferred_languages"),requested=="auto")
        language=supports_language(model,requested)
        if verifier:
            candidates=preferred if language=="auto" and preferred is not None else [l for l in model["languages"] if l!="auto"] if language=="auto" else [language]
            if any(candidate not in verified["languages"] for candidate in candidates):
                raise ValueError("The verification model must support every candidate source language.")
        return {**options,"model":model["id"],"verification_model":verifier,
                "prompt":prompt,"live":live,"language":language,"requested_language":requested,"preferred_languages":preferred,
                "language_mode":"model_fixed" if len([l for l in model["languages"] if l!="auto"])==1 else "forced" if language!="auto" else None,
                "primary_revision":model.get("installed_revision",model.get("revision")),
                "verification_revision":verified.get("installed_revision",verified.get("revision")) if verifier else None}

    async def socket(ws):
        await ws.accept()
        session, runner = None, None
        owned = False
        try:
            raw = await asyncio.wait_for(ws.receive_text(),timeout=10)
            if len(raw)>8192: raise ValueError("Start message is too large.")
            if admission.kind=="model_removal":raise BusyError("A model is being removed. Wait before recording.")
            options=validate(json.loads(raw))
            if not ready(): raise BusyError("The API is preparing or unavailable. Wait for /health ready before recording.")
            session=AudioSession(config,engine,options,ws.send_json,admission)
            await admission.acquire("primary",session.cancelled)
            owned=True
            runner=asyncio.create_task(session.run())
            session_start=time.monotonic()
            while not runner.done():
                remaining=config.max_seconds-(time.monotonic()-session_start)
                if remaining<=0 and not session.finishing:
                    session.limit_reached=True;session.finish()
                receive=asyncio.create_task(ws.receive() if session.finishing else
                    asyncio.wait_for(ws.receive(),min(config.idle_timeout_seconds,max(0.001,remaining))))
                done,_=await asyncio.wait((receive,runner),return_when=asyncio.FIRST_COMPLETED)
                if runner in done:
                    receive.cancel()
                    await asyncio.gather(receive,return_exceptions=True)
                    break
                try:message=receive.result()
                except TimeoutError:
                    if time.monotonic()-session_start>=config.max_seconds:
                        session.limit_reached=True;session.finish();continue
                    raise
                if message["type"] == "websocket.disconnect":
                    session.cancel()
                    break
                if message.get("bytes") is not None:
                    session.feed(message["bytes"])
                elif message.get("text") is not None:
                    if len(message["text"])>1024: raise ValueError("Control message too large.")
                    control=json.loads(message["text"])
                    if control.get("type") == "finish": session.finish()
                    elif control.get("type") == "cancel": session.cancel()
                    else: raise ValueError("Unknown control message.")
            if runner:
                await asyncio.shield(runner)
        except (WebSocketDisconnect, asyncio.CancelledError):
            if session: session.cancel()
        except (ValueError, BusyError, TimeoutError) as exc:
            if session: session.cancel()
            try: await ws.send_json({"type":"session.error","message":"Audio stream stalled. Received text is preserved." if isinstance(exc,TimeoutError) else str(exc)})
            except Exception: pass
        except Exception:
            if session: session.cancel()
            try: await ws.send_json({"type":"session.error","message":"Local transcription failed. Your received text is preserved."})
            except Exception: pass
        finally:
            if runner:
                # Cancellation is cooperative. Join before releasing model ownership.
                try:await join(runner)
                except (asyncio.CancelledError,Exception):pass
            if owned: admission.release()
            try: await ws.close()
            except Exception: pass

    async def batch(request):
        cancelled=threading.Event()
        try:
            if not ready(): raise BusyError("The API is preparing or unavailable.")
            async with admission.own("primary",cancelled):
                tested_model=None
                try:
                    fields,audio=await read_multipart(request,{name:16384 for name in
                        ("model","language","prompt","response_format","preferred_languages")})
                    model=catalog.require(fields.get("model",""))
                    requested=normalize_language(fields.get("language","auto")) or "auto"
                    language=supports_language(model,requested)
                    preferred=preferred_for_model(model["languages"],
                        json.loads(fields["preferred_languages"]) if "preferred_languages" in fields else None,requested=="auto")
                    fmt=fields.get("response_format","json")
                    if fmt not in ("json","text","verbose_json"): raise ValueError("Unsupported response format.")
                    arguments=(audio,fields.get("prompt",""),model["id"],language,cancelled)
                    if language=="auto" and preferred is not None:arguments+= (preferred,)
                    result=await run_worker(engine.transcribe,*arguments,
                        cancelled=cancelled,timeout=config.inference_timeout_seconds)
                    if request.url.path.endswith("/test"):
                        tested_model=model["id"]
                    if fmt=="text": return PlainTextResponse(result["text"])
                    return JSONResponse({"text":result["text"]} if fmt=="json" else
                                        {"task":"transcribe",**result,"segments":[]})
                finally:
                    try: await run_worker(engine.unload,cancelled=cancelled)
                    except Exception:
                        admission.unavailable=True
                        raise RuntimeError("Model cleanup failed.") from None
                    if tested_model is not None:
                        catalog.mark_tested(tested_model)
        except BusyError as exc: return error(str(exc),409)
        except ValueError as exc: return error(str(exc))
        except Exception: return error("Transcription failed. Check candidate API availability.",500)

    routes=[Route("/health",health),Route("/v1/models",models),
            Route("/v1/audio/normalizations",create_normalization_endpoint(config,admission,ready,error),methods=["POST"]),
            Route("/v1/audio/transcriptions",batch,methods=["POST"]),
            Route("/v1/audio/verifications",create_verification_endpoint(config,engine,catalog,admission,ready,error),methods=["POST"]),
            Route("/v1/models/test",batch,methods=["POST"]),
            WebSocketRoute("/v1/audio/sessions",socket)]
    from .imports import Imports
    imports=Imports(config,catalog,admission,ready,engine)
    routes.extend(imports.routes())
    if speech is not None or speech_models is not None:
        from .speech import make_speech_endpoint, make_speech_language_endpoint, model_routes
        speech_admission = asyncio.Lock()
        routes.append(Route("/v1/audio/speech", make_speech_endpoint(speech, error, speech_models, speech_admission), methods=["POST"]))
        if speech_models is not None:
            routes.append(Route("/v1/audio/speech/stream",
                                make_speech_endpoint(speech, error, speech_models, speech_admission, streaming=True),
                                methods=["POST"]))
            routes.append(Route("/v1/audio/speech/language", make_speech_language_endpoint(speech_models, error),
                                methods=["POST"]))
            routes.extend(model_routes(speech_models, error))
    if hasattr(engine,"catalog"):
        engine.catalog=catalog
    app=Starlette(routes=routes)
    app.state.catalog,app.state.admission=catalog,admission
    app.state.imports=imports
    app.state.validate=validate
    app.state.engine=engine
    if application_keys is not None:
        from .application_keys import ApplicationKeyGuard
        return LoopbackGuard(ApplicationKeyGuard(app, application_keys))
    return LoopbackGuard(app)
