"""Localize only the server's fixed report text; interpolate identifiers and evidence afterwards."""
from contextvars import ContextVar

language = ContextVar("report_language",default="auto")
STRINGS = {
    "PostgreSQL returned {} rows. Result columns are {}.": ("PostgreSQL ने {} पंक्तियाँ लौटाईं। परिणाम के कॉलम हैं {}।", "PostgreSQL {} వరుసలు ఇచ్చింది. ఫలితంలోని కాలమ్‌లు {}."),
    "The scan retained at least half the examined rows. Check representative filter selectivity before adding an index.": ("स्कैन में कम से कम आधी जाँची गई पंक्तियाँ चुनी गईं। इंडेक्स जोड़ने से पहले फ़िल्टर की चयनात्मकता जाँचें।", "స్కాన్ పరిశీలించిన వరుసల్లో కనీసం సగం ఎంచుకుంది. ఇండెక్స్ జోడించే ముందు ఫిల్టర్ ఎంపికను పరిశీలించండి."),
    "Removed integer addition by zero from the filter. Full results and column metadata matched in one read-only snapshot.": ("फ़िल्टर से शून्य जोड़ने की क्रिया हटाई गई। एक ही रीड-ओनली स्नैपशॉट में सभी परिणाम और कॉलम मेटाडेटा समान थे।", "ఫిల్టర్ నుంచి సున్నా కూడిక తొలగించాం. ఒకే రీడ్-ఓన్లీ స్నాప్‌షాట్‌లో పూర్తి ఫలితాలు, కాలమ్ వివరాలు సరిపోలాయి."),
    "PostgreSQL executed this correction. Confirm that the results match your intended business logic.": ("PostgreSQL ने यह संशोधित क्वेरी चलाई। जाँचें कि परिणाम आपके इच्छित व्यावसायिक तर्क के अनुरूप हैं।", "PostgreSQL సవరించిన క్వెరీని అమలు చేసింది. ఫలితాలు మీ ఉద్దేశానికి సరిపోతాయో పరిశీలించండి."),
    "Additional indexes consume storage and add write overhead.": ("अतिरिक्त इंडेक्स स्थान लेते हैं और लिखने की लागत बढ़ाते हैं।", "అదనపు ఇండెక్స్‌లకు నిల్వ అవసరం మరియు రైట్ ఖర్చు పెరుగుతుంది."),
    "Removed redundant DISTINCT inside EXISTS. Both scalar results and column metadata matched in one read-only snapshot.": ("EXISTS से अनावश्यक DISTINCT हटाया गया। एक ही रीड-ओनली स्नैपशॉट में मान और कॉलम मेटाडेटा समान थे।", "EXISTS లో అనవసరమైన DISTINCT తొలగించాం. ఒకే రీడ్-ఓన్లీ స్నాప్‌షాట్‌లో ఫలితం మరియు కాలమ్ వివరాలు సరిపోలాయి."),
    "Sequential scans observed on {}.": ("इन तालिकाओं पर क्रमिक स्कैन देखा गया: {}।","ఈ పట్టికలపై వరుస స్కాన్ కనిపించింది: {}."),
    "Measured execution time for the original SQL: {} ms.": ("मूल SQL का मापा गया निष्पादन समय: {} ms।","అసలు SQL కొలిచిన అమలు సమయం: {} ms."),
    "Execution timing unavailable.": ("निष्पादन समय उपलब्ध नहीं है।","అమలు సమయం అందుబాటులో లేదు."),
    "No index recommendation established from this plan.": ("इस योजना से कोई इंडेक्स अनुशंसा स्थापित नहीं हुई।","ఈ ప్రణాళిక ఆధారంగా సూచించదగిన సూచిక లేదు."),
    "Existing indexes could not be verified.": ("मौजूदा इंडेक्स सत्यापित नहीं हो सके।","ప్రస్తుత సూచికలను ధృవీకరించలేకపోయాం."),
    "An existing index has matching leading keys. Check its predicate and definition before tuning.": ("मौजूदा इंडेक्स की आरंभिक कुंजियाँ मेल खाती हैं। बदलाव से पहले इसकी शर्त और परिभाषा जाँचें।","ప్రస్తుత సూచిక ప్రారంభ కీలు సరిపోతున్నాయి. మార్పుకు ముందు దాని షరతు, నిర్వచనం తనిఖీ చేయండి."),
    "Consider testing this index on a representative workload.": ("इस इंडेक्स को प्रतिनिधि कार्यभार पर जाँचें।","ప్రాతినిధ్య పనిభారంపై ఈ సూచికను పరీక్షించండి."),
    "Replaced the scalar count test with an existence check. Both statements returned identical column names, types and complete rows in one read-only snapshot.": ("गिनती की जगह अस्तित्व जाँचा गया। एक ही रीड-ओनली स्नैपशॉट में दोनों कथनों के कॉलम नाम, प्रकार और सभी पंक्तियाँ समान थीं।","లెక్కింపుకు బదులు ఉనికిని తనిఖీ చేశాం. ఒకే రీడ్-ఓన్లీ స్నాప్‌షాట్‌లో రెండు స్టేట్‌మెంట్లు ఒకే కాలమ్ పేర్లు, రకాలు, పూర్తి వరుసలను ఇచ్చాయి."),
    "Measured execution time for the verified rewrite: {} ms.": ("सत्यापित संशोधन का मापा गया समय: {} ms।","ధృవీకరించిన మార్పు కొలిచిన అమలు సమయం: {} ms."),
    "Index changes are advisory. Individual plan timings do not establish a repeatable speedup.": ("इंडेक्स बदलाव सुझाव हैं। एक योजना का समय बार-बार होने वाला सुधार सिद्ध नहीं करता।","సూచిక మార్పులు సలహాలు. ఒక్క ప్రణాళిక సమయం స్థిరమైన వేగవృద్ధిని నిర్ధారించదు."),
}

def report_text(template,*args):
    lang=language.get()
    if lang in ("hi","te"):
        template=STRINGS[template][0 if lang=="hi" else 1]
    return template.format(*args)
