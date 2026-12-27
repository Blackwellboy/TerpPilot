import Foundation

// The words behind the checks in RedPenChecks.swift, in six languages. The same lists as in src/slips.py.

enum RedPenWords {
    static let days: [(String, String)] = [
        ("en", "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"),
        ("de", "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag"),
        ("fr", "lundi mardi mercredi jeudi vendredi samedi dimanche"),
        ("es", "lunes martes miércoles jueves viernes sábado domingo"),
        ("pt", "segunda-feira terça-feira quarta-feira quinta-feira sexta-feira sábado domingo"),
        ("it", "lunedì martedì mercoledì giovedì venerdì sabato domenica"),
    ]
    static let months: [(String, String)] = [
        ("en", "January February March April May June July August September October November December"),
        ("de", "Januar Februar März April Mai Juni Juli August September Oktober November Dezember"),
        ("fr", "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"),
        ("es", "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"),
        ("pt", "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro"),
        ("it", "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre"),
    ]
    static let small: [(String, String)] = [
        ("en", "the and you is we for to it"),
        ("de", "und der die das ich wir nicht ist"),
        ("fr", "le les et nous vous est pour je"),
        ("es", "el los y que para es con por"),
        ("pt", "os e que para com nao uma voce"),
        ("it", "il che per con non una sono di"),
    ]
    static let titles: Set<String> = Set("and doctor don dona dott dottore dottoressa dr e et frau herr herrn ing madame miss mister mlle mme monsieur mr mrs ms prof professor senor senora sig signor signora sir sr sra und y".split(separator: " ").map(String.init))
    static let nobody: Set<String> = Set("accounts admin billing buchhaltung contact empresa finance hello help hr info jobs kontakt mail marketing noreply office orders post press reply sales service support team ventas".split(separator: " ").map(String.init))
    static let numbered: Set<String> = Set("act chapter day exercise game group item lesson level number page part phase question room round scene section step table task team unit version volume week".split(separator: " ").map(String.init))
    /// First names that belong together. Only between names it knows is it sure that somebody else is greeted.
    static let nicks: [Set<String>] = """
        thomas tom tommy|robert rob bob bobby robbie|william will bill billy liam willy|richard rick dick richie|james jim jimmy jamie|john johnny jack jon|jonathan jon johnny|michael mike mick micky mikey|david dave davey|joseph joe joey|daniel dan danny
        matthew matt|anthony tony|christopher chris|christian chris|christina chris tina christine|christine chris tina christina|charles charlie chuck|edward ed eddie ted ned|theodore ted theo teddy|andrew andy drew|andreas andi andy|andrea andi andy andie|anton antonia toni tony|henry harry hank hal|harold harry hal|stephen steve steven|stefan steve|steven steve stephen|nicholas nick nico
        nicolas nick nico|benjamin ben benny|samuel sam sammy|samantha sam|samir sam|alexander alex sasha sandy al|alexandra alex sasha sandra|alejandro alex ale|alessandro alex ale|gregory greg|geoffrey geoff jeff|jeffrey jeff|kenneth ken kenny|ronald ron|donald don|patrick pat paddy|patricia pat patty tricia trish
        peter pete|philip phil|phillip phil|philipp phil|timothy tim timmy|tim timo|zachary zach zack|joshua josh|jacob jake jakob|nathan nate|nathaniel nate|raymond ray|lawrence larry|leonard leo len|frederick fred freddy|friedrich fritz fred|johannes hannes jo johann hans|maximilian max|maxwell max|sebastian seb basti|tobias tobi
        elizabeth liz beth lizzie eliza betty lisa|elisabeth lisa elli|katherine kate katie kathy kat|catherine kate cathy cat|katharina kathi kat|kathleen kathy|margaret maggie meg peggy|jennifer jen jenny|jessica jess jessie|rebecca becky becca|susan sue susie|deborah deb debbie|victoria vicky tori|abigail abby|pamela pam|barbara barb|judith judy
        amanda mandy|kimberly kim|cynthia cindy|sandra sandy|francisco paco pancho|jose pepe|ignacio nacho|giuseppe peppe beppe|guadalupe lupe|dolores lola|gabriel gabe|gabriela gaby|vincent vince vinnie|vincenzo enzo|lorenzo enzo renzo|antonio toni tony|manuel manu manny|emmanuel manu|dominic dom|dominik dom|oliver ollie|olivia liv|isabella bella izzy|isabel izzy bella
        natalie nat|natalia nat talia|veronica ronnie vero|roberto beto|eduardo edu|rafael rafa|fernando nando|martin marty|marcus marc mark|markus mark|arthur art|albert al bert|alan al|allison ali|alison ali|susanne susi|ursula uschi|angelina angie|angela angie|melissa mel|melanie mel|lucia lucy
        """.split(whereSeparator: { $0 == "|" || $0.isNewline }).map { Set($0.split(separator: " ").map(String.init)) }
    static let names: Set<String> = nicks.reduce(into: Set("""
        aaron adam adrian ahmed aisha alice amir amy ana angelika anita anja anna anne annie ashley bernd bianca brandon brian bruno camille carl carla carlos carmen carol caroline chloe claire
        clara claudia colin craig daniela diana diego dieter dmitri dylan elena eli ella ellen emily emma eric erik ethan eva fabian fatima felix fiona florian francesca frank franz gary george
        gerard gianni giulia grace guillaume hannah heather heidi heike helen helena holly hugo ian igor ines ingrid irene ivan jan jana jane janet jason javier jean joanna joanne jordan jorge
        juan julia julian julie julien jurgen justin karen karim karin karl kelly kevin klaus kyle lars laura lea lena leon leonie linda logan louis louise luca lucas luis luisa luke
        lydia maria marie marina mario marta martha martina mary mateo maya megan mehmet mia miguel mila mohamed monica monika nadia nancy nina noah nora omar oscar owen pablo paola paul
        paula paulo pedro petra pierre priya rachel rahul raj ralf ravi rosa ruth ryan sabine sara sarah scott sean sergio silvia simon sofia sofie sonia sophia sophie stefanie stella sven
        sylvia tanja tara teresa theresa thierry thorsten toby tracy trevor uwe valentina valeria vanessa vera viktor walter wendy werner wolfgang yuki yusuf zoe
        """.split(whereSeparator: \.isWhitespace).map(String.init))) { $0.formUnion($1) }
}
