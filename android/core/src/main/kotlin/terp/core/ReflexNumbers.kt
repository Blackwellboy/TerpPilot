package terp.core

/** src/languages.toml, zero through one hundred. A slash separates names for the same number. */
internal object ReflexNumbers {
    private fun numbers(vararg lines: String) = buildMap {
        var value = 0
        for (line in lines) for (entry in line.split('|')) {
            for (name in entry.split('/')) put(name, value)
            value++
        }
    }

    val german = numbers(
        "null|eins/ein/eine/einen/einer|zwei/zwo|drei|vier|fünf|sechs|sieben|acht|neun",
        "zehn|elf|zwölf|dreizehn|vierzehn|fünfzehn|sechzehn|siebzehn|achtzehn|neunzehn",
        "zwanzig|einundzwanzig|zweiundzwanzig|dreiundzwanzig|vierundzwanzig|fünfundzwanzig|sechsundzwanzig|siebenundzwanzig|achtundzwanzig|neunundzwanzig",
        "dreißig/dreissig|einunddreißig/einunddreissig|zweiunddreißig/zweiunddreissig|dreiunddreißig/dreiunddreissig|vierunddreißig/vierunddreissig|fünfunddreißig/fünfunddreissig|sechsunddreißig/sechsunddreissig|siebenunddreißig/siebenunddreissig|achtunddreißig/achtunddreissig|neununddreißig/neununddreissig",
        "vierzig|einundvierzig|zweiundvierzig|dreiundvierzig|vierundvierzig|fünfundvierzig|sechsundvierzig|siebenundvierzig|achtundvierzig|neunundvierzig",
        "fünfzig|einundfünfzig|zweiundfünfzig|dreiundfünfzig|vierundfünfzig|fünfundfünfzig|sechsundfünfzig|siebenundfünfzig|achtundfünfzig|neunundfünfzig",
        "sechzig|einundsechzig|zweiundsechzig|dreiundsechzig|vierundsechzig|fünfundsechzig|sechsundsechzig|siebenundsechzig|achtundsechzig|neunundsechzig",
        "siebzig|einundsiebzig|zweiundsiebzig|dreiundsiebzig|vierundsiebzig|fünfundsiebzig|sechsundsiebzig|siebenundsiebzig|achtundsiebzig|neunundsiebzig",
        "achtzig|einundachtzig|zweiundachtzig|dreiundachtzig|vierundachtzig|fünfundachtzig|sechsundachtzig|siebenundachtzig|achtundachtzig|neunundachtzig",
        "neunzig|einundneunzig|zweiundneunzig|dreiundneunzig|vierundneunzig|fünfundneunzig|sechsundneunzig|siebenundneunzig|achtundneunzig|neunundneunzig",
        "hundert/einhundert",
    )

    val spanish = numbers(
        "cero|uno/un/una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve",
        "diez|once|doce|trece|catorce|quince|dieciséis/dieciseis|diecisiete|dieciocho|diecinueve",
        "veinte|veintiuno/veintiún/veintiun|veintidós/veintidos|veintitrés/veintitres|veinticuatro|veinticinco|veintiséis/veintiseis|veintisiete|veintiocho|veintinueve",
        "treinta|treinta y uno/treinta y un|treinta y dos|treinta y tres|treinta y cuatro|treinta y cinco|treinta y seis|treinta y siete|treinta y ocho|treinta y nueve",
        "cuarenta|cuarenta y uno/cuarenta y un|cuarenta y dos|cuarenta y tres|cuarenta y cuatro|cuarenta y cinco|cuarenta y seis|cuarenta y siete|cuarenta y ocho|cuarenta y nueve",
        "cincuenta|cincuenta y uno/cincuenta y un|cincuenta y dos|cincuenta y tres|cincuenta y cuatro|cincuenta y cinco|cincuenta y seis|cincuenta y siete|cincuenta y ocho|cincuenta y nueve",
        "sesenta|sesenta y uno/sesenta y un|sesenta y dos|sesenta y tres|sesenta y cuatro|sesenta y cinco|sesenta y seis|sesenta y siete|sesenta y ocho|sesenta y nueve",
        "setenta|setenta y uno/setenta y un|setenta y dos|setenta y tres|setenta y cuatro|setenta y cinco|setenta y seis|setenta y siete|setenta y ocho|setenta y nueve",
        "ochenta|ochenta y uno/ochenta y un|ochenta y dos|ochenta y tres|ochenta y cuatro|ochenta y cinco|ochenta y seis|ochenta y siete|ochenta y ocho|ochenta y nueve",
        "noventa|noventa y uno/noventa y un|noventa y dos|noventa y tres|noventa y cuatro|noventa y cinco|noventa y seis|noventa y siete|noventa y ocho|noventa y nueve",
        "cien",
    ).let { base ->
        buildMap {
            putAll(base)
            put("veintiuna", 21)
            for ((name, value) in base) if (name.endsWith(" y uno")) put(name.dropLast(1) + "a", value)
        }
    }

    val french = numbers(
        "zéro/zero|un/une|deux|trois|quatre|cinq|six|sept|huit|neuf",
        "dix|onze|douze|treize|quatorze|quinze|seize|dix-sept|dix-huit|dix-neuf",
        "vingt|vingt et un/vingt et une|vingt-deux|vingt-trois|vingt-quatre|vingt-cinq|vingt-six|vingt-sept|vingt-huit|vingt-neuf",
        "trente|trente et un/trente et une|trente-deux|trente-trois|trente-quatre|trente-cinq|trente-six|trente-sept|trente-huit|trente-neuf",
        "quarante|quarante et un/quarante et une|quarante-deux|quarante-trois|quarante-quatre|quarante-cinq|quarante-six|quarante-sept|quarante-huit|quarante-neuf",
        "cinquante|cinquante et un/cinquante et une|cinquante-deux|cinquante-trois|cinquante-quatre|cinquante-cinq|cinquante-six|cinquante-sept|cinquante-huit|cinquante-neuf",
        "soixante|soixante et un/soixante et une|soixante-deux|soixante-trois|soixante-quatre|soixante-cinq|soixante-six|soixante-sept|soixante-huit|soixante-neuf",
        "soixante-dix/septante|soixante et onze/septante et un/septante et une|soixante-douze/septante-deux|soixante-treize/septante-trois|soixante-quatorze/septante-quatre|soixante-quinze/septante-cinq|soixante-seize/septante-six|soixante-dix-sept/septante-sept|soixante-dix-huit/septante-huit|soixante-dix-neuf/septante-neuf",
        "quatre-vingts/quatre-vingt/huitante|huitante et un/huitante et une/quatre-vingt-un/quatre-vingt-une|huitante-deux/quatre-vingt-deux|huitante-trois/quatre-vingt-trois|huitante-quatre/quatre-vingt-quatre|huitante-cinq/quatre-vingt-cinq|huitante-six/quatre-vingt-six|huitante-sept/quatre-vingt-sept|huitante-huit/quatre-vingt-huit|huitante-neuf/quatre-vingt-neuf",
        "quatre-vingt-dix/nonante|nonante et un/nonante et une/quatre-vingt-onze|nonante-deux/quatre-vingt-douze|nonante-trois/quatre-vingt-treize|nonante-quatre/quatre-vingt-quatorze|nonante-cinq/quatre-vingt-quinze|nonante-six/quatre-vingt-seize|nonante-sept/quatre-vingt-dix-sept|nonante-huit/quatre-vingt-dix-huit|nonante-neuf/quatre-vingt-dix-neuf",
        "cent",
    ).let { base ->
        buildMap {
            putAll(base)
            // 1990 French spelling joins compound numerals with hyphens, including "et".
            for ((name, value) in base) if (" et " in name) put(name.replace(" et ", "-et-"), value)
        }
    }

    val portuguese = numbers(
        "zero|um/uma|dois/duas|três|quatro|cinco|seis|sete|oito|nove",
        "dez|onze|doze|treze|quatorze/catorze|quinze|dezesseis/dezasseis|dezessete/dezassete|dezoito|dezenove/dezanove",
        "vinte|vinte e um/vinte e uma|vinte e dois/vinte e duas|vinte e três|vinte e quatro|vinte e cinco|vinte e seis|vinte e sete|vinte e oito|vinte e nove",
        "trinta|trinta e um/trinta e uma|trinta e dois/trinta e duas|trinta e três|trinta e quatro|trinta e cinco|trinta e seis|trinta e sete|trinta e oito|trinta e nove",
        "quarenta|quarenta e um/quarenta e uma|quarenta e dois/quarenta e duas|quarenta e três|quarenta e quatro|quarenta e cinco|quarenta e seis|quarenta e sete|quarenta e oito|quarenta e nove",
        "cinquenta|cinquenta e um/cinquenta e uma|cinquenta e dois/cinquenta e duas|cinquenta e três|cinquenta e quatro|cinquenta e cinco|cinquenta e seis|cinquenta e sete|cinquenta e oito|cinquenta e nove",
        "sessenta|sessenta e um/sessenta e uma|sessenta e dois/sessenta e duas|sessenta e três|sessenta e quatro|sessenta e cinco|sessenta e seis|sessenta e sete|sessenta e oito|sessenta e nove",
        "setenta|setenta e um/setenta e uma|setenta e dois/setenta e duas|setenta e três|setenta e quatro|setenta e cinco|setenta e seis|setenta e sete|setenta e oito|setenta e nove",
        "oitenta|oitenta e um/oitenta e uma|oitenta e dois/oitenta e duas|oitenta e três|oitenta e quatro|oitenta e cinco|oitenta e seis|oitenta e sete|oitenta e oito|oitenta e nove",
        "noventa|noventa e um/noventa e uma|noventa e dois/noventa e duas|noventa e três|noventa e quatro|noventa e cinco|noventa e seis|noventa e sete|noventa e oito|noventa e nove",
        "cem",
    ).let { base ->
        buildMap {
            putAll(base)
            for ((name, value) in base) if (name.endsWith("três")) put(name.replace("três", "tres"), value)
        }
    }

    val italian = numbers(
        "zero|uno/un/una|due|tre|quattro|cinque|sei|sette|otto|nove",
        "dieci|undici|dodici|tredici|quattordici|quindici|sedici|diciassette|diciotto|diciannove",
        "venti|ventuno/ventun|ventidue|ventitre/ventitré|ventiquattro|venticinque|ventisei|ventisette|ventotto|ventinove",
        "trenta|trentuno/trentun|trentadue|trentatre/trentatré|trentaquattro|trentacinque|trentasei|trentasette|trentotto|trentanove",
        "quaranta|quarantuno/quarantun|quarantadue|quarantatre/quarantatré|quarantaquattro|quarantacinque|quarantasei|quarantasette|quarantotto|quarantanove",
        "cinquanta|cinquantuno/cinquantun|cinquantadue|cinquantatre/cinquantatré|cinquantaquattro|cinquantacinque|cinquantasei|cinquantasette|cinquantotto|cinquantanove",
        "sessanta|sessantuno/sessantun|sessantadue|sessantatre/sessantatré|sessantaquattro|sessantacinque|sessantasei|sessantasette|sessantotto|sessantanove",
        "settanta|settantuno/settantun|settantadue|settantatre/settantatré|settantaquattro|settantacinque|settantasei|settantasette|settantotto|settantanove",
        "ottanta|ottantuno/ottantun|ottantadue|ottantatre/ottantatré|ottantaquattro|ottantacinque|ottantasei|ottantasette|ottantotto|ottantanove",
        "novanta|novantuno/novantun|novantadue|novantatre/novantatré|novantaquattro|novantacinque|novantasei|novantasette|novantotto|novantanove",
        "cento",
    )
}
