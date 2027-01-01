"""Sai Agent TECH channel - topic config: feeds, keywords, slots, dialects, the 19:00 'tech for humans' rotation and health seeds.
Only technology (AI, mobiles, cars/EVs, gadgets) and tech/science that helps people. Free RSS only."""

V = 'https://www.theverge.com/rss/'
GN = 'https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q='
GN_TECH = 'https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en'
GN_HEALTH = 'https://news.google.com/rss/headlines/section/topic/HEALTH?hl=en-IN&gl=IN&ceid=IN:en'
GN_SCIENCE = 'https://news.google.com/rss/headlines/section/topic/SCIENCE?hl=en-IN&gl=IN&ceid=IN:en'
FEEDS = {
    'verge': V + 'index.xml', 'verge-ai': V + 'ai-artificial-intelligence/index.xml', 'verge-tech': V + 'tech/index.xml',
    'verge-transport': V + 'transportation/index.xml', 'engadget': 'https://www.engadget.com/rss.xml',
    'gadgets360': 'https://feeds.feedburner.com/gadgets360-latest', 'androidauthority': 'https://www.androidauthority.com/feed/',
    '9to5google': 'https://9to5google.com/feed/', '9to5mac': 'https://9to5mac.com/feed/', 'gizmochina': 'https://www.gizmochina.com/feed/',
    'ars-gadgets': 'https://feeds.arstechnica.com/arstechnica/gadgets', 'electrek': 'https://electrek.co/feed/',
    'rushlane': 'https://www.rushlane.com/feed', 'motorbeam': 'https://www.motorbeam.com/feed/', 'gn-tech': GN_TECH,
    # optional: blocked from the build sandbox, may work on GitHub runners
    'techcrunch': 'https://techcrunch.com/feed/', '91mobiles': 'https://www.91mobiles.com/hub/feed/',
    'venturebeat': 'https://venturebeat.com/feed/', 'gsmarena': 'https://www.gsmarena.com/rss-news-reviews.php3',
    # health / science (reliable sources only)
    'sd-health': 'https://www.sciencedaily.com/rss/top/health.xml', 'sd-science': 'https://www.sciencedaily.com/rss/top/science.xml',
    'sd-fitness': 'https://www.sciencedaily.com/rss/health_medicine/fitness.xml', 'sd-nutrition': 'https://www.sciencedaily.com/rss/health_medicine/nutrition.xml',
    'medicalxpress': 'https://medicalxpress.com/rss-feed/', 'who': 'https://www.who.int/rss-feeds/news-english.xml',
    'gn-health': GN_HEALTH, 'gn-science': GN_SCIENCE,
}

TECH_KW = (r'\bAI\b|artificial intelligence|chatgpt|openai|gemini|claude|llm|robot|phone|smartphone|iphone|android|galaxy|pixel|laptop|tablet|chip|'
           r'processor|gadget|smartwatch|earbuds|headphone|camera|\bEVs?\b|electric|battery|car\b|cars\b|SUV|scooter|charging|software|app\b|apps\b|tech|'
           r'device|implant|sensor|drone|satellite|computer|wearable|VR\b|AR\b|headset|display|5G|wi-?fi|bluetooth')
SKIP_KW = r'\bdeals?\b|% off|coupon|discount|black friday|cyber monday|giveaway|promo code|best .* to buy|gift guide|lowest price|on sale'

TOPICS = {
    'mobiles': {'name': 'Mobiles & Gadgets', 'te': 'మొబైల్స్',
                'feeds': ['gadgets360', 'androidauthority', '9to5google', '9to5mac', 'gizmochina', 'verge-tech', 'engadget', 'ars-gadgets', 'gsmarena', '91mobiles'],
                'gn': ['smartphone launch', 'new phone India launch', 'smartwatch earbuds launch'],
                'kw': r'phone|smartphone|iphone|galaxy|pixel|oneplus|xiaomi|redmi|realme|vivo|oppo|iqoo|poco|motorola|nothing|honor|huawei|android|\bios\b|tablet|ipad|'
                      r'smartwatch|watch|earbuds|foldable|laptop|macbook|chromebook|gadget|headphones|wearable',
                'clips': ['smartphone', 'mobile phone hand', 'smartphone screen', 'laptop', 'earphones', 'smartwatch', 'electronics', 'touchscreen'],
                'tags': ['mobiles', 'smartphone', 'telugutech', 'newphone', 'gadgets']},
    'ai': {'name': 'AI', 'te': 'ఏఐ',
           'feeds': ['verge-ai', 'verge', 'engadget', 'gn-tech', 'techcrunch', 'venturebeat', '9to5google', '9to5mac'],
           'gn': ['AI tool launch', 'artificial intelligence new feature', 'OpenAI Google Gemini update'],
           'kw': r'\bAI\b|artificial intelligence|chatgpt|openai|gemini|claude|anthropic|\bLLM|copilot|grok|deepseek|machine learning|chatbot|\bagents?\b|neural|llama|mistral',
           'clips': ['computer', 'data center', 'circuit board', 'laptop typing', 'robot', 'server', 'technology', 'computer code'],
           'tags': ['AI', 'artificialintelligence', 'chatgpt', 'telugutech', 'ainews']},
    'cars': {'name': 'Cars & EVs', 'te': 'కార్లు',
             'feeds': ['verge-transport', 'electrek', 'rushlane', 'motorbeam', 'engadget', 'verge'],
             'gn': ['electric car launch India', 'EV launch India', 'new car launch India'],
             'kw': r'\bEVs?\b|electric (?:car|vehicle|scooter|bike|motorcycle|truck|bus|suv)|\bcar\b|\bcars\b|\bSUV|tesla|byd|tata|mahindra|maruti|hyundai|kia|toyota|honda|'
                   r'ola electric|ather|bajaj|tvs|royal enfield|charging|self-driving|autonomous|robotaxi|motorcycle|scooter|sedan|hatchback|vehicle',
             'clips': ['electric car', 'car driving', 'electric vehicle charging', 'car', 'highway traffic', 'motorcycle', 'car interior', 'road'],
             'tags': ['cars', 'EV', 'electriccar', 'telugutech', 'carnews']},
}

# user 2027-01-02: cover medical technology - what doctors/scientists discovered, new cures (eyes, heart, cancer, brain ...), a new area every day
MEDTECH = {'id': 'm', 'name': 'Medical technology', 'health': False,
     'themes': [
         ('eyes', ['retina implant blindness cure', 'eye treatment new technology', 'gene therapy vision restore', 'glaucoma cataract new treatment']),
         ('heart', ['heart disease new technology', 'artificial heart device', 'heart surgery robot']),
         ('cancer', ['cancer new treatment technology', 'cancer vaccine trial', 'AI cancer detection']),
         ('brain', ['brain implant patients', 'Alzheimer new treatment', 'stroke recovery technology']),
         ('diabetes', ['diabetes new technology', 'artificial pancreas', 'insulin cure stem cell']),
         ('surgery-robots', ['robotic surgery new', 'surgical robot India hospital', 'remote surgery']),
         ('hearing', ['hearing loss gene therapy', 'cochlear implant new technology']),
         ('bones-limbs', ['bionic limb prosthetic new', '3D printed organ bone', 'spinal cord injury walk again']),
         ('ai-doctors', ['AI diagnosis doctors', 'AI medical scan', 'new medical device approved']),
         ('kidney-liver', ['kidney new treatment technology', 'pig organ transplant', 'lab grown organ']),
         ('teeth-skin', ['tooth regrowth drug', 'dental technology new', 'skin regeneration technology']),
         ('genes', ['CRISPR gene editing patients', 'gene therapy approved', 'rare disease cure new']),
     ],
     'feeds': ['medicalxpress', 'sd-health', 'gn-health', 'gn-science'],
     'kw': r'treat|therapy|cure|patients?|doctors?|surg|implant|device|trial|approv|FDA|gene|CRISPR|stem cell|vaccine|diagnos|scan|retina|eye|vision|blind|glaucoma|cataract|'
           r'heart|cancer|tumou?r|brain|alzheimer|stroke|diabet|insulin|kidney|liver|transplant|organ|prosthe|bionic|hearing|deaf|tooth|dental|skin|robot|\bAI\b'}

# 19:00 'tech for humans' slot: rotates daily through (a)-(e)
HUMANS = [
    {'id': 'a', 'name': 'Tech that helps people', 'health': False,
     'themes': [  # (a) rotates its own theme too, so it is not the same every time
         ('hearing', ['hearing aid technology', 'deaf technology innovation', 'cochlear implant new']),
         ('paralysis-bci', ['brain-computer interface', 'Neuralink', 'paralysis technology walk']),
         ('vision', ['technology for blind', 'Neuralink Blindsight', 'visually impaired technology']),
         ('prosthetics', ['prosthetic limb technology', 'bionic arm', 'exoskeleton']),
         ('elderly', ['elderly care technology', 'technology for seniors', 'fall detection']),
         ('medical-devices', ['medical device approval', 'medical technology breakthrough', 'health tech device']),
         ('farming', ['farming technology India farmers', 'agritech drone farmers', 'smart farming']),
         ('education', ['education technology students', 'edtech AI students India']),
         ('safety', ['safety technology app women', 'road safety technology', 'emergency SOS technology']),
         ('disaster-climate', ['disaster warning technology', 'flood early warning technology', 'climate technology']),
         ('accessibility', ['accessibility technology', 'assistive technology', 'accessibility feature phone'])],
     'feeds': ['verge', 'engadget', 'ars-gadgets', 'gn-tech'],
     'kw': r'accessib|assistive|blind|visually impaired|deaf|hearing|wheelchair|prosthe|bionic|paraly|neuralink|blindsight|brain implant|brain-computer|\bBCI\b|'
           r'exoskeleton|disabilit|medical device|health tech|diagnos|surgery|surgical|glucose|sign language|screen reader|implant|stroke|elderly|seniors|'
           r'farm|agri|crop|students?|edtech|e-learning|safety (?:app|device|feature|tech)|\bSOS\b|emergency alert|early warning|disaster|flood|earthquake|cyclone|climate tech|patients?|hospital|cancer|heart'},
    {'id': 'b', 'name': 'Miracle science that helps people', 'health': False,
     'themes': [('breakthrough', ['medical breakthrough', 'gene therapy', 'new treatment trial results', 'space discovery', 'climate science breakthrough'])],
     'feeds': ['sd-science', 'sd-health', 'medicalxpress', 'gn-science', 'gn-health'],
     'kw': r'gene|therapy|breakthrough|trial|discover|scientists|researchers|study|space|nasa|isro|climate|vaccine|treatment|patients?|cells?|brain|cancer|telescope|planet'},
    {'id': 'c', 'name': 'Fitness & nutrition science', 'health': True,
     'themes': [('fitness', ['exercise study health', 'strength training study', 'protein intake study', 'muscle recovery sleep study', 'walking steps study'])],
     'feeds': ['sd-fitness', 'sd-nutrition', 'gn-health', 'sd-health'],
     'kw': r'exercise|workout|fitness|training|muscle|protein|diet|nutrition|walking|running|recovery|sleep|strength|yoga|physical activity|weight'},
    {'id': 'd', 'name': 'Traditional remedies vs science', 'health': True, 'ancient': True,
     'themes': [('remedies', ['ginger study', 'turmeric curcumin study', 'yoga pranayama study', 'honey cough study', 'home remedy research'])],
     'feeds': ['sd-health', 'sd-nutrition', 'gn-health'],
     'kw': r'ginger|turmeric|curcumin|cumin|ajwain|fenugreek|honey|tulsi|basil|yoga|pranayama|breathing|herbal|traditional|ayurved|remed'},
    {'id': 'e', 'name': 'Health tips for girls and boys', 'health': True, 'youth': True,
     'themes': [('youth', ['teen health study', 'period pain study', 'teen sleep study', 'teen mental health', 'acne study', 'pregnancy back pain'])],
     'feeds': ['sd-health', 'gn-health', 'who'],
     'kw': r'teen|adolescen|young people|period|menstrua|puberty|acne|skin|sleep|mental health|anxiety|students?|pregnan|youth'},
]

# Reusable seeds for the health subtopics: the slot never runs empty. Pages are fetched and used as the ONLY facts.
# Remedies: only common low-risk kitchen / household ones (no bhasmas, no toxic herbs, nothing for serious diseases or pregnancy).
SAFE_REMEDIES = r'ginger|turmeric|jeera|cumin|ajwain|carom|methi|fenugreek|honey|tulsi|holy basil|warm compress|heat|yoga|pranayama|breathing'
SEEDS = {
    'c': [
        {'name': 'Protein: food sources and safe amounts', 'pages': ['https://www.nhs.uk/live-well/eat-well/food-types/meat-nutrition/',
                                                              'https://en.wikipedia.org/wiki/Protein_(nutrient)'], 'pubmed': 'dietary protein requirement adults review', 'label': 'Protein'},
        {'name': 'Exercise guidelines for adults', 'pages': ['https://www.nhs.uk/live-well/exercise/exercise-guidelines/physical-activity-guidelines-for-adults-aged-19-to-64/'],
         'pubmed': 'resistance training health benefits review', 'label': 'Strength training'},
        {'name': 'Sleep and muscle recovery', 'pages': ['https://www.nhs.uk/every-mind-matters/mental-health-issues/sleep/'], 'pubmed': 'sleep muscle recovery athletes review',
         'label': 'Sleep & recovery'},
    ],
    'd': [
        {'name': 'Ginger for period pain', 'wiki': 'Ginger', 'ancient_wiki': 'Charaka Samhita', 'pubmed': 'ginger primary dysmenorrhea randomized', 'label': 'Ginger'},
        {'name': 'Turmeric (haldi)', 'wiki': 'Turmeric', 'ancient_wiki': 'Sushruta Samhita', 'pubmed': 'curcumin randomized trial review', 'label': 'Turmeric'},
        {'name': 'Honey for cough', 'wiki': 'Honey', 'ancient_wiki': 'Ashtanga Hridayam', 'pubmed': 'honey cough children systematic review', 'label': 'Honey'},
        {'name': 'Jeera (cumin) for digestion', 'wiki': 'Cumin', 'ancient_wiki': 'Charaka Samhita', 'pubmed': 'cumin irritable bowel syndrome', 'label': 'Jeera'},
        {'name': 'Ajwain (carom seeds)', 'wiki': 'Ajwain', 'ancient_wiki': 'Ayurveda', 'pubmed': 'Trachyspermum ammi pharmacological review', 'label': 'Ajwain'},
        {'name': 'Methi (fenugreek)', 'wiki': 'Fenugreek', 'ancient_wiki': 'Ayurveda', 'pubmed': 'fenugreek dysmenorrhea', 'label': 'Methi'},
        {'name': 'Tulsi (holy basil)', 'wiki': 'Ocimum tenuiflorum', 'ancient_wiki': 'Siddha medicine', 'pubmed': 'holy basil tulsi clinical review', 'label': 'Tulsi'},
        {'name': 'Yoga and pranayama', 'wiki': 'Pranayama', 'ancient_wiki': 'Yoga Sutras of Patanjali', 'pubmed': 'pranayama breathing stress randomized', 'label': 'Pranayama'},
        {'name': 'Warm compress for pain', 'wiki': 'Heat therapy', 'ancient_wiki': 'Ayurveda', 'pubmed': 'heat therapy primary dysmenorrhea', 'label': 'Warm compress'},
    ],
    'e': [
        {'name': 'Period pain relief', 'pages': ['https://www.nhs.uk/symptoms/period-pain/'], 'pubmed': 'exercise primary dysmenorrhea systematic review', 'label': 'Period pain'},
        {'name': 'Puberty: what changes', 'pages': ['https://www.nhs.uk/live-well/sexual-health/stages-of-puberty-what-happens-to-boys-and-girls/'], 'label': 'Puberty'},
        {'name': 'Sleep for teenagers', 'pages': ['https://www.nhs.uk/live-well/sleep-and-tiredness/sleep-tips-for-teenagers/'], 'pubmed': 'adolescent sleep duration health review', 'label': 'Teen sleep'},
        {'name': 'Acne and skin care', 'pages': ['https://www.nhs.uk/conditions/acne/'], 'label': 'Acne'},
        {'name': 'Mental health for young people', 'pages': ['https://www.nhs.uk/every-mind-matters/'], 'label': 'Mental health'},
        {'name': 'Back pain in pregnancy', 'pages': ['https://www.nhs.uk/pregnancy/related-conditions/common-symptoms/back-pain/'], 'pregnancy': True, 'label': 'Pregnancy back pain'},
        {'name': 'Nausea in pregnancy', 'pages': ['https://www.nhs.uk/pregnancy/related-conditions/common-symptoms/vomiting-and-morning-sickness/'], 'pregnancy': True, 'label': 'Pregnancy nausea'},
        {'name': 'Leg cramps in pregnancy', 'pages': ['https://www.nhs.uk/pregnancy/related-conditions/common-symptoms/leg-cramps/'], 'pregnancy': True, 'label': 'Pregnancy leg cramps'},
        {'name': 'Sleep in pregnancy', 'pages': ['https://www.nhs.uk/pregnancy/related-conditions/common-symptoms/sleep-problems/'], 'pregnancy': True, 'label': 'Pregnancy sleep'},
    ],
}
HUMAN_CLIPS = {'m': ['hospital', 'doctor', 'laboratory', 'surgery', 'medical', 'eye', 'scientist', 'microscope'], 'a': ['hospital', 'wheelchair', 'doctor', 'technology', 'farming', 'classroom', 'elderly', 'laboratory'],
               'b': ['laboratory', 'microscope', 'scientist', 'space', 'earth', 'hospital', 'telescope', 'dna'],
               'c': ['exercise', 'gym', 'running', 'vegetables', 'food', 'yoga', 'walking', 'sleep'],
               'd': ['ginger', 'turmeric', 'spices', 'honey', 'cooking', 'yoga', 'herbs', 'tea'],
               'e': ['yoga', 'walking', 'sleep', 'vegetables', 'water', 'students', 'exercise', 'tea']}

# slot -> (topic, dialect). 08:00 / 12:00 / 16:00 / 19:00 Shorts; 21:00 long roundup alternates dialect by day.
SLOTS = {0: ('mobiles', 'godavari'), 1: ('ai', 'hyderabad'), 2: ('cars', 'godavari'), 3: ('humans', 'hyderabad')}

DIALECTS = {
    'godavari': {'name': 'Godavari', 'tag': '(Godavari style)',
                 'how': 'Godavari (Konaseema / East & West Godavari) spoken Telugu, like a friendly Godavari youngster talking to a friend: warm, sweet, '
                        'playful, respectful. Use Godavari words and tone naturally a few times (not in every line): "andi", "emandi", "mari", "abbo", '
                        '"bhale", "ayyababoi", "enti sangathi", "chala baagundi andi", "kada", "sarle", "chudandi", "cheppanu kada". '},
    'hyderabad': {'name': 'Hyderabad', 'tag': '(Hyderabad style)',
                  'how': 'Telangana / Hyderabad spoken Telugu, like a Hyderabad friend at a chai adda: casual and lively. Use Hyderabadi and Telangana words '
                         'and tone naturally a few times (not in every line): "anna", "kya re", "baigan", "mast", "ekkada", "ganta", "ekdum", "pakka", '
                         '"jara", "gitla / atla", Telangana verbs like "ostundi", "potundi", "chesthundi", "cheyyali ra", "chudu ra", "telsa". '},
}
DISCLAIMER_TE = 'ఇది ఇన్ఫర్మేషన్ కోసం మాత్రమే, డాక్టర్ ని సలహా అడగండి.'
SEVERE_TE = 'నొప్పి ఎక్కువగా ఉంటే డాక్టర్ ని కలవండి.'
PREG_TE = 'ప్రెగ్నెన్సీ లో ఏ మందు, ఏ మూలిక అయినా డాక్టర్ చెప్పకుండా వాడకండి. మీ గైనకాలజిస్ట్ ని తప్పకుండా అడగండి.'
DISCLAIMER_EN = ('Health information only, not medical advice. Do not stop or change any medicine. Talk to a doctor before trying anything, '
                 'and see a doctor quickly if pain is severe. Pregnant? Ask your gynecologist first; never use herbs, supplements or medicines without them.')

HUMANS.insert(0, MEDTECH)
TECH_ROTATION = ['m', 'a', 'm', 'b']  # 2027-01-02: medical tech every other day; fitness/remedies/youth tips out (not technology)
