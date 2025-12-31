#!/usr/bin/env python3
"""
Add Missing Languages and Locations to Ontologies

Based on 2024-2025 job market research:
- Languages: Adding regional Indian languages, African languages, and emerging business languages
- Locations: Adding emerging tech hubs in Africa, Latin America, Eastern Europe, Central Asia
- Career Levels: Adding mappings for HR, Legal, Operations, Customer Success, Consulting
"""

import json
import os
from datetime import datetime

ONTOLOGIES_DIR = "ontologies"
LANGUAGES_FILE = os.path.join(ONTOLOGIES_DIR, "languages.json")
LOCATIONS_FILE = os.path.join(ONTOLOGIES_DIR, "locations.json")
CAREER_LEVELS_FILE = os.path.join(ONTOLOGIES_DIR, "career_levels.json")

# ============================================================================
# NEW LANGUAGES TO ADD (Based on 2024-2025 job market research)
# ============================================================================

NEW_LANGUAGES = {
    # Indian Regional Languages (India has 128M English speakers but 85% don't speak English)
    "marathi": {
        "canonical_name": "Marathi",
        "iso_639_1": "mr",
        "iso_639_2": "mar",
        "synonyms": ["marathi", "मराठी"],
        "native_regions": ["india"],
        "business_language_in": [],
        "total_speakers_millions": 83
    },
    "gujarati": {
        "canonical_name": "Gujarati",
        "iso_639_1": "gu",
        "iso_639_2": "guj",
        "synonyms": ["gujarati", "ગુજરાતી"],
        "native_regions": ["india"],
        "business_language_in": [],
        "total_speakers_millions": 57
    },
    "kannada": {
        "canonical_name": "Kannada",
        "iso_639_1": "kn",
        "iso_639_2": "kan",
        "synonyms": ["kannada", "ಕನ್ನಡ"],
        "native_regions": ["india"],
        "business_language_in": [],
        "total_speakers_millions": 44
    },
    "malayalam": {
        "canonical_name": "Malayalam",
        "iso_639_1": "ml",
        "iso_639_2": "mal",
        "synonyms": ["malayalam", "മലയാളം"],
        "native_regions": ["india"],
        "business_language_in": [],
        "total_speakers_millions": 38
    },
    "punjabi": {
        "canonical_name": "Punjabi",
        "iso_639_1": "pa",
        "iso_639_2": "pan",
        "synonyms": ["punjabi", "ਪੰਜਾਬੀ", "پنجابی"],
        "native_regions": ["india", "pakistan"],
        "business_language_in": [],
        "total_speakers_millions": 125
    },
    "odia": {
        "canonical_name": "Odia",
        "iso_639_1": "or",
        "iso_639_2": "ori",
        "synonyms": ["odia", "oriya", "ଓଡ଼ିଆ"],
        "native_regions": ["india"],
        "business_language_in": [],
        "total_speakers_millions": 38
    },

    # African Languages (Africa attracted $6.5B VC funding in 2024)
    "amharic": {
        "canonical_name": "Amharic",
        "iso_639_1": "am",
        "iso_639_2": "amh",
        "synonyms": ["amharic", "አማርኛ", "ethiopian"],
        "native_regions": ["ethiopia"],
        "business_language_in": ["ethiopia"],
        "total_speakers_millions": 57
    },
    "hausa": {
        "canonical_name": "Hausa",
        "iso_639_1": "ha",
        "iso_639_2": "hau",
        "synonyms": ["hausa", "هَرْشَن هَوْسَ"],
        "native_regions": ["nigeria", "niger"],
        "business_language_in": ["nigeria"],
        "total_speakers_millions": 80
    },
    "yoruba": {
        "canonical_name": "Yoruba",
        "iso_639_1": "yo",
        "iso_639_2": "yor",
        "synonyms": ["yoruba", "èdè yorùbá"],
        "native_regions": ["nigeria", "benin"],
        "business_language_in": ["nigeria"],
        "total_speakers_millions": 47
    },
    "igbo": {
        "canonical_name": "Igbo",
        "iso_639_1": "ig",
        "iso_639_2": "ibo",
        "synonyms": ["igbo", "asụsụ igbo"],
        "native_regions": ["nigeria"],
        "business_language_in": [],
        "total_speakers_millions": 45
    },
    "zulu": {
        "canonical_name": "Zulu",
        "iso_639_1": "zu",
        "iso_639_2": "zul",
        "synonyms": ["zulu", "isizulu"],
        "native_regions": ["south_africa"],
        "business_language_in": [],
        "total_speakers_millions": 27
    },
    "afrikaans": {
        "canonical_name": "Afrikaans",
        "iso_639_1": "af",
        "iso_639_2": "afr",
        "synonyms": ["afrikaans"],
        "native_regions": ["south_africa", "namibia"],
        "business_language_in": ["south_africa"],
        "total_speakers_millions": 17
    },
    "wolof": {
        "canonical_name": "Wolof",
        "iso_639_1": "wo",
        "iso_639_2": "wol",
        "synonyms": ["wolof", "senegalese"],
        "native_regions": ["senegal", "gambia"],
        "business_language_in": ["senegal"],
        "total_speakers_millions": 12
    },

    # Southeast Asian Languages
    "burmese": {
        "canonical_name": "Burmese",
        "iso_639_1": "my",
        "iso_639_2": "mya",
        "synonyms": ["burmese", "myanmar", "မြန်မာဘာသာ"],
        "native_regions": ["myanmar"],
        "business_language_in": ["myanmar"],
        "total_speakers_millions": 43
    },
    "khmer": {
        "canonical_name": "Khmer",
        "iso_639_1": "km",
        "iso_639_2": "khm",
        "synonyms": ["khmer", "cambodian", "ភាសាខ្មែរ"],
        "native_regions": ["cambodia"],
        "business_language_in": ["cambodia"],
        "total_speakers_millions": 16
    },
    "lao": {
        "canonical_name": "Lao",
        "iso_639_1": "lo",
        "iso_639_2": "lao",
        "synonyms": ["lao", "laotian", "ພາສາລາວ"],
        "native_regions": ["laos"],
        "business_language_in": ["laos"],
        "total_speakers_millions": 30
    },

    # European Regional Languages
    "catalan": {
        "canonical_name": "Catalan",
        "iso_639_1": "ca",
        "iso_639_2": "cat",
        "synonyms": ["catalan", "català", "valencian"],
        "native_regions": ["spain"],
        "business_language_in": ["spain"],
        "total_speakers_millions": 10
    },
    "basque": {
        "canonical_name": "Basque",
        "iso_639_1": "eu",
        "iso_639_2": "eus",
        "synonyms": ["basque", "euskara"],
        "native_regions": ["spain", "france"],
        "business_language_in": [],
        "total_speakers_millions": 1
    },
    "welsh": {
        "canonical_name": "Welsh",
        "iso_639_1": "cy",
        "iso_639_2": "cym",
        "synonyms": ["welsh", "cymraeg"],
        "native_regions": ["united_kingdom"],
        "business_language_in": [],
        "total_speakers_millions": 0.7
    },
    "lithuanian": {
        "canonical_name": "Lithuanian",
        "iso_639_1": "lt",
        "iso_639_2": "lit",
        "synonyms": ["lithuanian", "lietuvių"],
        "native_regions": ["lithuania"],
        "business_language_in": ["lithuania"],
        "english_friendly_market": True,
        "total_speakers_millions": 3
    },
    "latvian": {
        "canonical_name": "Latvian",
        "iso_639_1": "lv",
        "iso_639_2": "lav",
        "synonyms": ["latvian", "latviešu"],
        "native_regions": ["latvia"],
        "business_language_in": ["latvia"],
        "total_speakers_millions": 1.7
    },
    "estonian": {
        "canonical_name": "Estonian",
        "iso_639_1": "et",
        "iso_639_2": "est",
        "synonyms": ["estonian", "eesti"],
        "native_regions": ["estonia"],
        "business_language_in": ["estonia"],
        "english_friendly_market": True,
        "total_speakers_millions": 1.1
    },
    "serbian": {
        "canonical_name": "Serbian",
        "iso_639_1": "sr",
        "iso_639_2": "srp",
        "synonyms": ["serbian", "српски", "srpski"],
        "native_regions": ["serbia"],
        "business_language_in": ["serbia"],
        "total_speakers_millions": 12
    },
    "croatian": {
        "canonical_name": "Croatian",
        "iso_639_1": "hr",
        "iso_639_2": "hrv",
        "synonyms": ["croatian", "hrvatski"],
        "native_regions": ["croatia"],
        "business_language_in": ["croatia"],
        "total_speakers_millions": 5.5
    },
    "slovenian": {
        "canonical_name": "Slovenian",
        "iso_639_1": "sl",
        "iso_639_2": "slv",
        "synonyms": ["slovenian", "slovenščina"],
        "native_regions": ["slovenia"],
        "business_language_in": ["slovenia"],
        "total_speakers_millions": 2.5
    },
    "slovak": {
        "canonical_name": "Slovak",
        "iso_639_1": "sk",
        "iso_639_2": "slk",
        "synonyms": ["slovak", "slovenčina"],
        "native_regions": ["slovakia"],
        "business_language_in": ["slovakia"],
        "total_speakers_millions": 5
    },
    "bulgarian": {
        "canonical_name": "Bulgarian",
        "iso_639_1": "bg",
        "iso_639_2": "bul",
        "synonyms": ["bulgarian", "български"],
        "native_regions": ["bulgaria"],
        "business_language_in": ["bulgaria"],
        "total_speakers_millions": 8
    },

    # Central Asian Languages
    "kazakh": {
        "canonical_name": "Kazakh",
        "iso_639_1": "kk",
        "iso_639_2": "kaz",
        "synonyms": ["kazakh", "қазақ тілі"],
        "native_regions": ["kazakhstan"],
        "business_language_in": ["kazakhstan"],
        "total_speakers_millions": 13
    },
    "uzbek": {
        "canonical_name": "Uzbek",
        "iso_639_1": "uz",
        "iso_639_2": "uzb",
        "synonyms": ["uzbek", "oʻzbek"],
        "native_regions": ["uzbekistan"],
        "business_language_in": ["uzbekistan"],
        "total_speakers_millions": 35
    },

    # Sign Languages
    "american_sign_language": {
        "canonical_name": "American Sign Language",
        "iso_639_1": None,
        "iso_639_2": "ase",
        "synonyms": ["asl", "american sign language", "ameslan"],
        "native_regions": ["united_states", "canada"],
        "business_language_in": [],
        "total_speakers_millions": 0.5
    }
}

# ============================================================================
# NEW LOCATIONS TO ADD (Based on 2024-2025 emerging tech hubs research)
# ============================================================================

NEW_LOCATIONS = {
    # AFRICA (Lagos ranked #1 fastest-growing emerging tech ecosystem globally)
    "nigeria": {
        "canonical_name": "Nigeria",
        "synonyms": ["nigeria", "ng", "nigerian"],
        "regions": {
            "lagos": {
                "canonical_name": "Lagos",
                "description": "Fastest-growing emerging tech ecosystem globally (2025), fintech capital of Africa",
                "database_locations": ["Lagos, Nigeria"],
                "synonyms": ["lagos", "lagos nigeria", "eko"],
                "keywords": ["lagos", "fintech", "africa tech"],
                "confidence": 0.95,
                "tech_hub_ranking": "#1 Emerging (Dealroom 2025)"
            },
            "abuja": {
                "canonical_name": "Abuja",
                "description": "Nigerian capital, government tech and startups",
                "database_locations": ["Abuja, Nigeria"],
                "synonyms": ["abuja", "fct"],
                "keywords": ["abuja"],
                "confidence": 0.90
            }
        }
    },
    "kenya": {
        "canonical_name": "Kenya",
        "synonyms": ["kenya", "ke", "kenyan"],
        "regions": {
            "nairobi": {
                "canonical_name": "Nairobi",
                "description": "East African tech hub, $638M funding in 2024, agritech and healthtech leader",
                "database_locations": ["Nairobi, Kenya"],
                "synonyms": ["nairobi", "nairobi kenya", "silicon savannah"],
                "keywords": ["nairobi", "kenya tech"],
                "confidence": 0.95
            },
            "mombasa": {
                "canonical_name": "Mombasa",
                "description": "Coastal hub, port city",
                "database_locations": ["Mombasa, Kenya"],
                "synonyms": ["mombasa"],
                "keywords": ["mombasa"],
                "confidence": 0.85
            }
        }
    },
    "egypt": {
        "canonical_name": "Egypt",
        "synonyms": ["egypt", "eg", "egyptian"],
        "regions": {
            "cairo": {
                "canonical_name": "Cairo",
                "description": "Third-largest talent hub, ecosystem valued at $8.3B",
                "database_locations": ["Cairo, Egypt"],
                "synonyms": ["cairo", "cairo egypt", "القاهرة"],
                "keywords": ["cairo", "egypt tech"],
                "confidence": 0.95
            },
            "alexandria": {
                "canonical_name": "Alexandria",
                "description": "Second-largest city, growing tech scene",
                "database_locations": ["Alexandria, Egypt"],
                "synonyms": ["alexandria", "alex"],
                "keywords": ["alexandria"],
                "confidence": 0.85
            }
        }
    },
    "rwanda": {
        "canonical_name": "Rwanda",
        "synonyms": ["rwanda", "rw", "rwandan"],
        "regions": {
            "kigali": {
                "canonical_name": "Kigali",
                "description": "Digital hub for East Africa, Carnegie Mellon Africa campus, Smart Rwanda initiative",
                "database_locations": ["Kigali, Rwanda"],
                "synonyms": ["kigali", "kigali rwanda"],
                "keywords": ["kigali", "rwanda tech"],
                "confidence": 0.92
            }
        }
    },
    "senegal": {
        "canonical_name": "Senegal",
        "synonyms": ["senegal", "sn", "senegalese"],
        "regions": {
            "dakar": {
                "canonical_name": "Dakar",
                "description": "Pan-African tech hub for Francophone West Africa",
                "database_locations": ["Dakar, Senegal"],
                "synonyms": ["dakar", "dakar senegal"],
                "keywords": ["dakar", "senegal tech"],
                "confidence": 0.90
            }
        }
    },
    "ghana": {
        "canonical_name": "Ghana",
        "synonyms": ["ghana", "gh", "ghanaian"],
        "regions": {
            "accra": {
                "canonical_name": "Accra",
                "description": "West African tech hub, Google's first Africa AI center",
                "database_locations": ["Accra, Ghana"],
                "synonyms": ["accra", "accra ghana"],
                "keywords": ["accra", "ghana tech"],
                "confidence": 0.92
            }
        }
    },
    "namibia": {
        "canonical_name": "Namibia",
        "synonyms": ["namibia", "na", "namibian"],
        "regions": {
            "windhoek": {
                "canonical_name": "Windhoek",
                "description": "41% startup growth 2021-2024, renewable energy focus",
                "database_locations": ["Windhoek, Namibia"],
                "synonyms": ["windhoek"],
                "keywords": ["windhoek", "namibia tech"],
                "confidence": 0.85
            }
        }
    },

    # LATIN AMERICA
    "brazil": {
        "canonical_name": "Brazil",
        "synonyms": ["brazil", "br", "brazilian", "brasil"],
        "regions": {
            "sao_paulo": {
                "canonical_name": "São Paulo",
                "description": "Largest Latin American tech hub",
                "database_locations": ["São Paulo, Brazil", "Sao Paulo, Brazil"],
                "synonyms": ["sao paulo", "são paulo", "sp", "sampa"],
                "keywords": ["sao paulo", "brazil tech"],
                "confidence": 0.95
            },
            "rio_de_janeiro": {
                "canonical_name": "Rio de Janeiro",
                "description": "10,000 m² tech centre, Web Summit 2024 generated BRL 1.2B",
                "database_locations": ["Rio de Janeiro, Brazil"],
                "synonyms": ["rio", "rio de janeiro", "rj"],
                "keywords": ["rio", "brazil tech"],
                "confidence": 0.95
            },
            "belo_horizonte": {
                "canonical_name": "Belo Horizonte",
                "description": "Ranked #4 in Dealroom's emerging tech ecosystems",
                "database_locations": ["Belo Horizonte, Brazil"],
                "synonyms": ["belo horizonte", "bh", "beagá"],
                "keywords": ["belo horizonte"],
                "confidence": 0.90
            },
            "curitiba": {
                "canonical_name": "Curitiba",
                "description": "Ranked #6 in emerging tech ecosystems",
                "database_locations": ["Curitiba, Brazil"],
                "synonyms": ["curitiba"],
                "keywords": ["curitiba"],
                "confidence": 0.88
            },
            "florianopolis": {
                "canonical_name": "Florianópolis",
                "description": "Silicon Island of Brazil",
                "database_locations": ["Florianópolis, Brazil", "Florianopolis, Brazil"],
                "synonyms": ["florianopolis", "floripa"],
                "keywords": ["florianopolis"],
                "confidence": 0.88
            }
        }
    },
    "mexico": {
        "canonical_name": "Mexico",
        "synonyms": ["mexico", "mx", "mexican", "méxico"],
        "regions": {
            "mexico_city": {
                "canonical_name": "Mexico City",
                "description": "35% increase in VC funding, largest LatAm market",
                "database_locations": ["Mexico City, Mexico", "Ciudad de México, Mexico"],
                "synonyms": ["mexico city", "cdmx", "ciudad de mexico", "df"],
                "keywords": ["mexico city", "cdmx"],
                "confidence": 0.95
            },
            "guadalajara": {
                "canonical_name": "Guadalajara",
                "description": "Mexico's Silicon Valley, strong government support",
                "database_locations": ["Guadalajara, Mexico"],
                "synonyms": ["guadalajara", "gdl"],
                "keywords": ["guadalajara"],
                "confidence": 0.92
            },
            "monterrey": {
                "canonical_name": "Monterrey",
                "description": "Industrial tech hub, nearshoring destination",
                "database_locations": ["Monterrey, Mexico"],
                "synonyms": ["monterrey", "mty"],
                "keywords": ["monterrey"],
                "confidence": 0.92
            }
        }
    },
    "colombia": {
        "canonical_name": "Colombia",
        "synonyms": ["colombia", "co", "colombian"],
        "regions": {
            "bogota": {
                "canonical_name": "Bogotá",
                "description": "Growing startup ecosystem, fintech hub",
                "database_locations": ["Bogotá, Colombia", "Bogota, Colombia"],
                "synonyms": ["bogota", "bogotá"],
                "keywords": ["bogota"],
                "confidence": 0.92
            },
            "medellin": {
                "canonical_name": "Medellín",
                "description": "Innovation city, digital nomad hub",
                "database_locations": ["Medellín, Colombia", "Medellin, Colombia"],
                "synonyms": ["medellin", "medellín"],
                "keywords": ["medellin"],
                "confidence": 0.92
            }
        }
    },
    "argentina": {
        "canonical_name": "Argentina",
        "synonyms": ["argentina", "ar", "argentinian"],
        "regions": {
            "buenos_aires": {
                "canonical_name": "Buenos Aires",
                "description": "South American tech hub, strong developer talent",
                "database_locations": ["Buenos Aires, Argentina"],
                "synonyms": ["buenos aires", "bsas", "ba"],
                "keywords": ["buenos aires"],
                "confidence": 0.95
            }
        }
    },
    "chile": {
        "canonical_name": "Chile",
        "synonyms": ["chile", "cl", "chilean"],
        "regions": {
            "santiago": {
                "canonical_name": "Santiago",
                "description": "Startup Chile program, stable economy",
                "database_locations": ["Santiago, Chile"],
                "synonyms": ["santiago", "santiago chile"],
                "keywords": ["santiago"],
                "confidence": 0.92
            }
        }
    },
    "peru": {
        "canonical_name": "Peru",
        "synonyms": ["peru", "pe", "peruvian"],
        "regions": {
            "lima": {
                "canonical_name": "Lima",
                "description": "Emerging fintech and e-commerce hub",
                "database_locations": ["Lima, Peru"],
                "synonyms": ["lima"],
                "keywords": ["lima"],
                "confidence": 0.88
            }
        }
    },

    # EASTERN EUROPE (Strong tech talent, EU-backed accelerators)
    "lithuania": {
        "canonical_name": "Lithuania",
        "synonyms": ["lithuania", "lt", "lithuanian"],
        "regions": {
            "vilnius": {
                "canonical_name": "Vilnius",
                "description": "Fintech powerhouse, most startup-friendly fintech regulations in EU",
                "database_locations": ["Vilnius, Lithuania"],
                "synonyms": ["vilnius"],
                "keywords": ["vilnius", "lithuania fintech"],
                "confidence": 0.92,
                "english_friendly": True
            },
            "kaunas": {
                "canonical_name": "Kaunas",
                "description": "Second-largest city, IT sector growth",
                "database_locations": ["Kaunas, Lithuania"],
                "synonyms": ["kaunas"],
                "keywords": ["kaunas"],
                "confidence": 0.85
            }
        }
    },
    "estonia": {
        "canonical_name": "Estonia",
        "synonyms": ["estonia", "ee", "estonian"],
        "regions": {
            "tallinn": {
                "canonical_name": "Tallinn",
                "description": "E-residency, Pipedrive, most startups per capita",
                "database_locations": ["Tallinn, Estonia"],
                "synonyms": ["tallinn"],
                "keywords": ["tallinn", "estonia tech"],
                "confidence": 0.95,
                "english_friendly": True
            },
            "tartu": {
                "canonical_name": "Tartu",
                "description": "Biotech, AI, and health innovation hub",
                "database_locations": ["Tartu, Estonia"],
                "synonyms": ["tartu"],
                "keywords": ["tartu"],
                "confidence": 0.88
            }
        }
    },
    "latvia": {
        "canonical_name": "Latvia",
        "synonyms": ["latvia", "lv", "latvian"],
        "regions": {
            "riga": {
                "canonical_name": "Riga",
                "description": "Baltic tech hub, growing startup scene",
                "database_locations": ["Riga, Latvia"],
                "synonyms": ["riga"],
                "keywords": ["riga"],
                "confidence": 0.90
            }
        }
    },
    "romania": {
        "canonical_name": "Romania",
        "synonyms": ["romania", "ro", "romanian"],
        "regions": {
            "bucharest": {
                "canonical_name": "Bucharest",
                "description": "Home to UiPath (global RPA leader), strong IT outsourcing",
                "database_locations": ["Bucharest, Romania"],
                "synonyms": ["bucharest", "bucuresti"],
                "keywords": ["bucharest", "romania tech"],
                "confidence": 0.92
            },
            "cluj": {
                "canonical_name": "Cluj-Napoca",
                "description": "Silicon Valley of Romania, university talent",
                "database_locations": ["Cluj-Napoca, Romania", "Cluj, Romania"],
                "synonyms": ["cluj", "cluj-napoca", "cluj napoca"],
                "keywords": ["cluj"],
                "confidence": 0.90
            }
        }
    },
    "bulgaria": {
        "canonical_name": "Bulgaria",
        "synonyms": ["bulgaria", "bg", "bulgarian"],
        "regions": {
            "sofia": {
                "canonical_name": "Sofia",
                "description": "Low-cost tech talent, growing startup ecosystem",
                "database_locations": ["Sofia, Bulgaria"],
                "synonyms": ["sofia"],
                "keywords": ["sofia"],
                "confidence": 0.88
            }
        }
    },
    "ukraine": {
        "canonical_name": "Ukraine",
        "synonyms": ["ukraine", "ua", "ukrainian"],
        "regions": {
            "kyiv": {
                "canonical_name": "Kyiv",
                "description": "Major IT outsourcing hub, strong developer talent",
                "database_locations": ["Kyiv, Ukraine", "Kiev, Ukraine"],
                "synonyms": ["kyiv", "kiev"],
                "keywords": ["kyiv", "ukraine tech"],
                "confidence": 0.85
            },
            "lviv": {
                "canonical_name": "Lviv",
                "description": "IT hub in Western Ukraine",
                "database_locations": ["Lviv, Ukraine"],
                "synonyms": ["lviv"],
                "keywords": ["lviv"],
                "confidence": 0.82
            }
        }
    },
    "serbia": {
        "canonical_name": "Serbia",
        "synonyms": ["serbia", "rs", "serbian"],
        "regions": {
            "belgrade": {
                "canonical_name": "Belgrade",
                "description": "Growing tech scene, competitive salaries",
                "database_locations": ["Belgrade, Serbia"],
                "synonyms": ["belgrade", "beograd"],
                "keywords": ["belgrade"],
                "confidence": 0.88
            }
        }
    },
    "croatia": {
        "canonical_name": "Croatia",
        "synonyms": ["croatia", "hr", "croatian"],
        "regions": {
            "zagreb": {
                "canonical_name": "Zagreb",
                "description": "EU member, growing tech sector",
                "database_locations": ["Zagreb, Croatia"],
                "synonyms": ["zagreb"],
                "keywords": ["zagreb"],
                "confidence": 0.88
            }
        }
    },
    "slovenia": {
        "canonical_name": "Slovenia",
        "synonyms": ["slovenia", "si", "slovenian"],
        "regions": {
            "ljubljana": {
                "canonical_name": "Ljubljana",
                "description": "Small but vibrant tech scene",
                "database_locations": ["Ljubljana, Slovenia"],
                "synonyms": ["ljubljana"],
                "keywords": ["ljubljana"],
                "confidence": 0.85
            }
        }
    },

    # TURKEY (Istanbul ranked #2 in emerging ecosystems)
    "turkey": {
        "canonical_name": "Turkey",
        "synonyms": ["turkey", "tr", "turkish", "türkiye"],
        "regions": {
            "istanbul": {
                "canonical_name": "Istanbul",
                "description": "Ranked #2 emerging tech ecosystem, home to Getir ($1B+ raised)",
                "database_locations": ["Istanbul, Turkey"],
                "synonyms": ["istanbul", "constantinople"],
                "keywords": ["istanbul", "turkey tech"],
                "confidence": 0.95,
                "tech_hub_ranking": "#2 Emerging (Dealroom 2025)"
            },
            "ankara": {
                "canonical_name": "Ankara",
                "description": "Capital city, defense tech",
                "database_locations": ["Ankara, Turkey"],
                "synonyms": ["ankara"],
                "keywords": ["ankara"],
                "confidence": 0.85
            },
            "izmir": {
                "canonical_name": "Izmir",
                "description": "Growing tech scene",
                "database_locations": ["Izmir, Turkey"],
                "synonyms": ["izmir"],
                "keywords": ["izmir"],
                "confidence": 0.82
            }
        }
    },

    # CENTRAL ASIA
    "kazakhstan": {
        "canonical_name": "Kazakhstan",
        "synonyms": ["kazakhstan", "kz", "kazakh"],
        "regions": {
            "almaty": {
                "canonical_name": "Almaty",
                "description": "Central Asian tech hub, fintech growth",
                "database_locations": ["Almaty, Kazakhstan"],
                "synonyms": ["almaty", "alma-ata"],
                "keywords": ["almaty"],
                "confidence": 0.85
            },
            "astana": {
                "canonical_name": "Astana",
                "description": "Capital city, AIFC financial center",
                "database_locations": ["Astana, Kazakhstan", "Nur-Sultan, Kazakhstan"],
                "synonyms": ["astana", "nur-sultan"],
                "keywords": ["astana"],
                "confidence": 0.85
            }
        }
    },
    "uzbekistan": {
        "canonical_name": "Uzbekistan",
        "synonyms": ["uzbekistan", "uz", "uzbek"],
        "regions": {
            "tashkent": {
                "canonical_name": "Tashkent",
                "description": "Emerging tech market, IT park initiative",
                "database_locations": ["Tashkent, Uzbekistan"],
                "synonyms": ["tashkent"],
                "keywords": ["tashkent"],
                "confidence": 0.80
            }
        }
    }
}

# ============================================================================
# ADDITIONAL CAREER LEVEL MAPPINGS
# ============================================================================

NEW_CAREER_MAPPINGS = {
    "human_resources": {
        "IC1": "HR Coordinator",
        "IC2": "HR Specialist",
        "IC3": "Senior HR Specialist",
        "IC4": "HR Business Partner",
        "IC5": "Principal HR Business Partner",
        "IC6": "Distinguished HR Strategist",
        "M1": "HR Manager",
        "M2": "Senior HR Manager",
        "M3": "Director of HR",
        "M4": "VP of HR",
        "M5": "SVP of HR",
        "M6": "CHRO"
    },
    "legal": {
        "IC1": "Legal Assistant",
        "IC2": "Legal Counsel",
        "IC3": "Senior Legal Counsel",
        "IC4": "Principal Legal Counsel",
        "IC5": "Associate General Counsel",
        "IC6": "Deputy General Counsel",
        "M1": "Legal Manager",
        "M2": "Senior Legal Manager",
        "M3": "Director of Legal",
        "M4": "VP of Legal",
        "M5": "SVP of Legal",
        "M6": "General Counsel / CLO"
    },
    "operations": {
        "IC1": "Operations Coordinator",
        "IC2": "Operations Specialist",
        "IC3": "Senior Operations Specialist",
        "IC4": "Operations Lead",
        "IC5": "Principal Operations Manager",
        "IC6": "Distinguished Operations Expert",
        "M1": "Operations Manager",
        "M2": "Senior Operations Manager",
        "M3": "Director of Operations",
        "M4": "VP of Operations",
        "M5": "SVP of Operations",
        "M6": "COO"
    },
    "customer_success": {
        "IC1": "Customer Success Associate",
        "IC2": "Customer Success Manager",
        "IC3": "Senior Customer Success Manager",
        "IC4": "Strategic Customer Success Manager",
        "IC5": "Principal Customer Success Manager",
        "IC6": "Distinguished Customer Success Expert",
        "M1": "Customer Success Team Lead",
        "M2": "Senior Customer Success Manager",
        "M3": "Director of Customer Success",
        "M4": "VP of Customer Success",
        "M5": "SVP of Customer Success",
        "M6": "Chief Customer Officer"
    },
    "consulting": {
        "IC1": "Analyst",
        "IC2": "Consultant",
        "IC3": "Senior Consultant",
        "IC4": "Manager / Engagement Manager",
        "IC5": "Principal / Associate Partner",
        "IC6": "Senior Partner",
        "M1": "Consulting Manager",
        "M2": "Senior Consulting Manager",
        "M3": "Director",
        "M4": "Vice President",
        "M5": "Senior Vice President",
        "M6": "Managing Partner"
    },
    "research": {
        "IC1": "Research Assistant",
        "IC2": "Researcher",
        "IC3": "Senior Researcher",
        "IC4": "Staff Researcher",
        "IC5": "Principal Researcher",
        "IC6": "Research Fellow",
        "M1": "Research Manager",
        "M2": "Senior Research Manager",
        "M3": "Director of Research",
        "M4": "VP of Research",
        "M5": "SVP of Research",
        "M6": "Chief Research Officer"
    },
    "communications": {
        "IC1": "Communications Coordinator",
        "IC2": "Communications Specialist",
        "IC3": "Senior Communications Specialist",
        "IC4": "Communications Lead",
        "IC5": "Principal Communications Strategist",
        "IC6": "Distinguished Communications Expert",
        "M1": "Communications Manager",
        "M2": "Senior Communications Manager",
        "M3": "Director of Communications",
        "M4": "VP of Communications",
        "M5": "SVP of Communications",
        "M6": "Chief Communications Officer"
    },
    "supply_chain": {
        "IC1": "Supply Chain Coordinator",
        "IC2": "Supply Chain Analyst",
        "IC3": "Senior Supply Chain Analyst",
        "IC4": "Supply Chain Lead",
        "IC5": "Principal Supply Chain Manager",
        "IC6": "Distinguished Supply Chain Expert",
        "M1": "Supply Chain Manager",
        "M2": "Senior Supply Chain Manager",
        "M3": "Director of Supply Chain",
        "M4": "VP of Supply Chain",
        "M5": "SVP of Supply Chain",
        "M6": "Chief Supply Chain Officer"
    }
}


def load_json(filepath):
    """Load JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filepath, data):
    """Save JSON file with pretty formatting."""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def update_languages():
    """Add new languages to languages.json."""
    data = load_json(LANGUAGES_FILE)

    added = 0
    for lang_key, lang_data in NEW_LANGUAGES.items():
        if lang_key not in data.get("languages", {}):
            data["languages"][lang_key] = lang_data
            added += 1
            print(f"  + Added language: {lang_data['canonical_name']}")

    # Update metadata
    data["schema_metadata"]["total_languages"] = len(data["languages"])
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat() + "Z"
    data["schema_metadata"]["version"] = "2.0.0"

    save_json(LANGUAGES_FILE, data)
    return added


def update_locations():
    """Add new locations to locations.json."""
    data = load_json(LOCATIONS_FILE)

    countries_added = 0
    cities_added = 0

    for country_key, country_data in NEW_LOCATIONS.items():
        if country_key not in data.get("locations", {}):
            data["locations"][country_key] = country_data
            countries_added += 1
            cities_added += len(country_data.get("regions", {}))
            print(f"  + Added country: {country_data['canonical_name']} ({len(country_data.get('regions', {}))} cities)")
        else:
            # Country exists, add missing regions
            existing_regions = data["locations"][country_key].get("regions", {})
            for region_key, region_data in country_data.get("regions", {}).items():
                if region_key not in existing_regions:
                    if "regions" not in data["locations"][country_key]:
                        data["locations"][country_key]["regions"] = {}
                    data["locations"][country_key]["regions"][region_key] = region_data
                    cities_added += 1
                    print(f"  + Added city: {region_data['canonical_name']} to {country_data['canonical_name']}")

    # Update metadata
    data["schema_metadata"]["total_countries"] = len(data["locations"])
    total_cities = sum(len(c.get("regions", {})) for c in data["locations"].values())
    data["schema_metadata"]["total_cities"] = total_cities
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat() + "Z"
    data["schema_metadata"]["version"] = "4.0.0"

    save_json(LOCATIONS_FILE, data)
    return countries_added, cities_added


def update_career_levels():
    """Add new career level mappings to career_levels.json."""
    data = load_json(CAREER_LEVELS_FILE)

    added = 0
    for func_key, func_mapping in NEW_CAREER_MAPPINGS.items():
        if func_key not in data.get("level_mapping_to_functions", {}):
            data["level_mapping_to_functions"][func_key] = func_mapping
            added += 1
            print(f"  + Added function mapping: {func_key}")

    # Update metadata
    data["schema_metadata"]["last_updated"] = datetime.now().isoformat() + "Z"
    data["schema_metadata"]["version"] = "2.0.0"

    save_json(CAREER_LEVELS_FILE, data)
    return added


def main():
    print("=" * 70)
    print("  LANGUAGES, LOCATIONS & CAREER LEVELS UPDATE")
    print("  Based on 2024-2025 Job Market Research")
    print("=" * 70)
    print()

    # Update Languages
    print("UPDATING LANGUAGES...")
    print("-" * 40)
    languages_added = update_languages()
    print(f"\nTotal new languages added: {languages_added}")

    print()

    # Update Locations
    print("UPDATING LOCATIONS...")
    print("-" * 40)
    countries_added, cities_added = update_locations()
    print(f"\nTotal new countries added: {countries_added}")
    print(f"Total new cities added: {cities_added}")

    print()

    # Update Career Levels
    print("UPDATING CAREER LEVEL MAPPINGS...")
    print("-" * 40)
    career_mappings_added = update_career_levels()
    print(f"\nTotal new function mappings added: {career_mappings_added}")

    print()
    print("=" * 70)
    print("  UPDATE COMPLETE")
    print("=" * 70)
    print()
    print("Summary:")
    print(f"  - Languages: +{languages_added} (Indian, African, SEA, European regional)")
    print(f"  - Countries: +{countries_added}")
    print(f"  - Cities: +{cities_added} (Africa, LatAm, Eastern Europe, Central Asia)")
    print(f"  - Career Functions: +{career_mappings_added} (HR, Legal, Ops, CS, Consulting)")
    print()
    print("Key additions based on research:")
    print("  - Lagos (Nigeria): #1 fastest-growing emerging tech ecosystem")
    print("  - Istanbul (Turkey): #2 emerging tech ecosystem")
    print("  - Nairobi, Cairo, Kigali: Major African tech hubs")
    print("  - Vilnius, Tallinn: EU fintech powerhouses")
    print("  - Mexico City, São Paulo: LatAm tech leaders")


if __name__ == "__main__":
    main()
