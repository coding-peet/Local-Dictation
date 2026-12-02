package local.palanote.phone;

import android.content.SharedPreferences;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

// Run on a JVM against android.jar. Only the SharedPreferences interface is used.
public final class PhoneCacheTest {
    public static void main(String[] args) {
        Map<String, String> values = new HashMap<>();
        SharedPreferences.Editor editor = (SharedPreferences.Editor) Proxy.newProxyInstance(
            PhoneCacheTest.class.getClassLoader(), new Class[]{SharedPreferences.Editor.class},
            (proxy, method, argv) -> {
                if (method.getName().equals("putString")) {
                    values.put((String)argv[0], (String)argv[1]);
                    return proxy;
                }
                if (method.getName().equals("remove")) {
                    values.remove(argv[0]);
                    return proxy;
                }
                if (method.getName().equals("apply")) return null;
                throw new AssertionError(method);
            });
        SharedPreferences prefs = (SharedPreferences) Proxy.newProxyInstance(
            PhoneCacheTest.class.getClassLoader(), new Class[]{SharedPreferences.class},
            (proxy, method, argv) -> {
                if (method.getName().equals("edit")) return editor;
                if (method.getName().equals("getString")) return values.getOrDefault(argv[0], (String)argv[1]);
                throw new AssertionError(method);
            });
        if (Store.arrivalChange(true, false, true, true) != Store.ArrivalChange.CLEAR
                || Store.arrivalChange(true, true, false, true) != Store.ArrivalChange.RELOCATE
                || Store.arrivalChange(true, true, false, false) != Store.ArrivalChange.CLEAR
                || Store.arrivalChange(true, true, true, true) != Store.ArrivalChange.KEEP)
            throw new AssertionError("Re-pairing left an alert at the old location or enabled it without consent");
        if (Arrival.acceptsArrival(false, null, null) || Arrival.acceptsArrival(true, "new", "old")
                || Arrival.acceptsArrival(true, "new", null) || !Arrival.acceptsArrival(true, "new", "new")
                || !Arrival.acceptsArrival(true, null, null))
            throw new AssertionError("Stale callback or incompatible pre-upgrade alert handling");
        values.put("items", "offline shopping");
        values.put("keep", "offline notes");
        Store.commitPair(prefs, "moved shop", true, Store.ArrivalChange.RELOCATE);
        if (!"offline shopping".equals(values.get("items")) || !"offline notes".equals(values.get("keep")))
            throw new AssertionError("Offline data was lost when the owner only moved the shop");
        Store.commitPair(prefs, "new", false, Store.ArrivalChange.CLEAR);
        if (Store.publishSnapshot(prefs, "old", "old list", "old notes")
                || values.containsKey("items") || values.containsKey("keep"))
            throw new AssertionError("Previous Bridge data published after a re-pair");
        if (!Store.publishSnapshot(prefs, "new", "new list", "new notes")
                || !"new list".equals(values.get("items")) || !"new notes".equals(values.get("keep")))
            throw new AssertionError("Current snapshot did not publish both feeds");
    }
}
