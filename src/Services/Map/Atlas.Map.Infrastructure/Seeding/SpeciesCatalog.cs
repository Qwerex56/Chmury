using Atlas.Map.Domain;

namespace Atlas.Map.Infrastructure.Seeding;

/// <summary>Startowy słownik gatunków z opisami do atlasu. Te same identyfikatory zna serwis Predykcja.</summary>
internal static class SpeciesCatalog
{
    public static IReadOnlyList<MushroomSpecies> All { get; } =
    [
        MushroomSpecies.Create(
            "borowik-szlachetny", "Borowik szlachetny", "Boletus edulis", Edibility.Jadalny, 6, 10, "#8d5524",
            "Kapelusz brązowy, gładki, do 25 cm. Pory białe, z wiekiem żółtozielone. Trzon gruby, z białą siateczką. " +
            "Rośnie w lasach świerkowych, sosnowych i bukowych. Uwaga na goryczaka żółciowego (różowe pory, ciemna siateczka)."),
        MushroomSpecies.Create(
            "podgrzybek-brunatny", "Podgrzybek brunatny", "Imleria badia", Edibility.Jadalny, 7, 11, "#6d4c41",
            "Kapelusz kasztanowobrązowy, w wilgoci lepki. Pory żółtawe, po uciśnięciu sinieją. " +
            "Bardzo częsty w borach sosnowych i świerkowych, zwłaszcza jesienią."),
        MushroomSpecies.Create(
            "kania", "Czubajka kania", "Macrolepiota procera", Edibility.Jadalny, 7, 10, "#bcaaa4",
            "Duży kapelusz (do 30 cm) z brązowymi łuskami, trzon wysoki z ruchomym pierścieniem i wężowym wzorem. " +
            "Polany i skraje lasów. Młode okazy można pomylić z muchomorami: zbieraj tylko dorosłe, z ruchomym pierścieniem."),
        MushroomSpecies.Create(
            "kurka", "Pieprznik jadalny (kurka)", "Cantharellus cibarius", Edibility.Jadalny, 6, 10, "#f4a300",
            "Żółty owocnik z listewkami zbiegającymi na trzon zamiast blaszek, owocowy zapach. " +
            "Rośnie gromadnie w mchu w lasach sosnowych i liściastych, często po ciepłych deszczach."),
        MushroomSpecies.Create(
            "maslak-zwyczajny", "Maślak zwyczajny", "Suillus luteus", Edibility.Jadalny, 6, 11, "#c49a2c",
            "Kapelusz brązowy, bardzo śliski, pod spodem żółte pory. Na trzonie błoniasty pierścień. " +
            "Rośnie wyłącznie pod sosnami, często w młodnikach. Przed przyrządzeniem zdejmij skórkę."),
        MushroomSpecies.Create(
            "kozlarz-babka", "Koźlarz babka", "Leccinum scabrum", Edibility.Jadalny, 6, 10, "#a1887f",
            "Kapelusz szarobrązowy, trzon biały z ciemnymi łuseczkami. Rośnie pod brzozami, także w parkach i na wrzosowiskach."),
        MushroomSpecies.Create(
            "rydz", "Mleczaj rydz", "Lactarius deliciosus", Edibility.Jadalny, 8, 10, "#e65100",
            "Pomarańczowy kapelusz z koncentrycznymi strefami, po zranieniu wydziela pomarańczowe mleczko, które zielenieje. " +
            "Młode bory sosnowe i trawiaste zręby."),
        MushroomSpecies.Create(
            "opienka-miodowa", "Opieńka miodowa", "Armillaria mellea", Edibility.Jadalny, 9, 11, "#d4a017",
            "Miodowożółte kapelusze w dużych kępach na pniach i korzeniach drzew. Spożywać tylko po długim obgotowaniu."),
        MushroomSpecies.Create(
            "goryczak-zolciowy", "Goryczak żółciowy", "Tylopilus felleus", Edibility.Niejadalny, 6, 10, "#9e9d24",
            "Wygląda jak borowik, ale ma różowawe pory i ciemną siateczkę na trzonie. Bardzo gorzki: jeden owocnik psuje całą potrawę."),
        MushroomSpecies.Create(
            "muchomor-czerwony", "Muchomor czerwony", "Amanita muscaria", Edibility.Trujacy, 7, 11, "#d32f2f",
            "Czerwony kapelusz z białymi kosmkami, białe blaszki, pierścień i bulwa u podstawy. Trujący, pod brzozami i świerkami."),
        MushroomSpecies.Create(
            "muchomor-sromotnikowy", "Muchomor sromotnikowy", "Amanita phalloides", Edibility.Trujacy, 7, 10, "#7cb342",
            "Najgroźniejszy grzyb w Polsce. Kapelusz oliwkowozielony, blaszki zawsze białe, pierścień i bulwa w pochwie. " +
            "Mylony z gąską zielonką i czubajką. Objawy zatrucia pojawiają się po 6–24 godzinach."),
    ];
}
