namespace LocalDictation.Core;

public static class SpeechSamples
{
    public static string For(string language) => language switch
    {
        "ar" => "كان الصباح هادئًا عند البحيرة. هل تسمع صوت الماء؟",
        "bg" => "Утрото край езерото беше тихо. Чуваш ли водата?",
        "cs" => "Ráno u jezera bylo klidné. Slyšíš vodu?",
        "da" => "Morgenen ved søen var stille. Kan du høre vandet?",
        "de" => "Am See war es an diesem Morgen still. Hörst du das Wasser?",
        "el" => "Το πρωί στη λίμνη ήταν ήσυχο. Ακούς το νερό;",
        "es" => "La mañana junto al lago era tranquila. ¿Oyes el agua?",
        "et" => "Hommik järve ääres oli vaikne. Kas sa kuuled vett?",
        "fi" => "Aamu järven rannalla oli hiljainen. Kuuletko veden?",
        "fr" => "La matinée au bord du lac était calme. Entends-tu l’eau ?",
        "hi" => "झील के किनारे सुबह शांत थी। क्या तुम्हें पानी की आवाज़ सुनाई देती है?",
        "hr" => "Jutro kraj jezera bilo je mirno. Čuješ li vodu?",
        "hu" => "Csendes volt a reggel a tónál. Hallod a vizet?",
        "id" => "Pagi di tepi danau terasa tenang. Apakah kamu mendengar suara air?",
        "it" => "La mattina al lago era tranquilla. Senti l’acqua?",
        "ja" => "湖の朝は静かでした。水の音が聞こえますか？",
        "ko" => "호숫가의 아침은 조용했습니다. 물소리가 들리나요?",
        "lt" => "Rytas prie ežero buvo ramus. Ar girdi vandenį?",
        "lv" => "Rīts pie ezera bija kluss. Vai tu dzirdi ūdeni?",
        "nl" => "De ochtend aan het meer was stil. Hoor je het water?",
        "pl" => "Poranek nad jeziorem był spokojny. Słyszysz wodę?",
        "pt" => "A manhã junto ao lago estava tranquila. Ouves a água?",
        "ro" => "Dimineața la lac era liniștită. Auzi apa?",
        "ru" => "Утро у озера было тихим. Ты слышишь воду?",
        "sk" or "sk-SK" => "Pri jazere bolo ráno ticho. Počuješ vodu? Počkajme chvíľu.",
        "sl" => "Jutro ob jezeru je bilo tiho. Slišiš vodo?",
        "sv" => "Morgonen vid sjön var stilla. Hör du vattnet?",
        "tr" => "Göl kıyısında sabah sessizdi. Suyun sesini duyuyor musun?",
        "uk" => "Ранок біля озера був тихим. Чуєш воду?",
        "vi" => "Buổi sáng bên hồ thật yên tĩnh. Bạn có nghe tiếng nước không?",
        _ => "It was quiet by the lake that morning. Can you hear the water?"
    };
}
