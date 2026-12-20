#!/usr/bin/env python3
"""
Classification pharmacologique déterministe (référentiel OMS / ATC & DCI)
et normalisation DCI sans sel pour la base AMMPS Maroc.
Aucune IA générative : 100 % basé sur les DCI officielles et segments-clés OMS (INN).
"""

from __future__ import annotations

import re
import unicodedata

SALT_SUFFIXES = (
    "chlorhydrate",
    "chlohydrate",  # faute présente dans la base AMMPS
    "dichlorhydrate",
    "sodique",
    "disodique",
    "monosodique",
    "potassique",
    "magnesium",
    "calcique",
    "dihydrate",
    "monohydrate",
    "trihydrate",
    "anhydre",
    "sulfate",
    "bisulfate",
    "maleate",
    "oxalate",
    "fumarate",
    "hemifumarate",
    "besilate",
    "besylate",
    "tartrate",
    "bitartrate",
    "acetate",
    "diacetate",
    "phosphate",
    "propionate",
    "dipropionate",
    "valerate",
    "furoate",
    "mesilate",
    "mesylate",
    "tosilate",
    "trometamol",
    "citrate",
    "lactate",
    "gluconate",
    "bromhydrate",
    "nitrate",
    "succinate",
    "ethylsuccinate",
    "stearate",
    "palmitate",
    "benzoate",
    "pamoate",
    "embonate",
    "esylate",
    "lysine",
    "arginine",
    "tert butylamine",
)

# Ne jamais retirer le sel sur ces électrolytes/molécules minérales
KEEP_EXACT_MINERALS = {
    "chlorure de sodium",
    "chlorure de potassium",
    "chlorure de calcium",
    "chlorure de magnesium",
    "bicarbonate de sodium",
    "valproate de sodium",
    "alginate de sodium",
    "cromoglicate de sodium",
    "fusidate de sodium",
    "levothyroxine sodique",
}


def norm(value: str) -> str:
    nfd = unicodedata.normalize("NFD", value or "")
    no_accents = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    cleaned = re.sub(r"[^a-z0-9\s/]", " ", no_accents.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _clean_single_dci(part: str) -> str:
    # Retire les sels entre parenthèses, ex. "ESCITALOPRAM (OXALATE)" -> "ESCITALOPRAM"
    s = re.sub(r"\([^)]*\)", " ", part)
    s = norm(s).replace("/", " ")
    s = re.sub(r"\s+", " ", s).strip()
    if not s or s in KEEP_EXACT_MINERALS:
        return s

    # Retire les suffixes de sels en fin de chaîne (ex. "ESOMEPRAZOLE MAGNESIUM")
    changed = True
    while changed:
        changed = False
        for suffix in SALT_SUFFIXES:
            if s.endswith(" " + suffix):
                candidate = s[: -(len(suffix) + 1)].strip()
                if len(candidate) >= 3:
                    s = candidate
                    changed = True
                    break
    return s


def canonical_dci_key(substance: str) -> str:
    """
    Clé canonique de molécule sans sel pour trouver tous les génériques exacts.
    Les associations (A // B) restent strictement distinctes des monothérapies (A).
    """
    raw = (substance or "").strip()
    if not raw or raw == "-":
        return ""
    parts = [p.strip() for p in re.split(r"//|\+", raw) if p.strip()]
    cleaned = sorted({_clean_single_dci(p) for p in parts if _clean_single_dci(p)})
    return " + ".join(cleaned)


# Correspondances exactes DCI -> Famille thérapeutique (OMS / ATC)
EXACT_FAMILIES: dict[str, str] = {
    # Antalgiques / Antipyrétiques
    "paracetamol": "Antalgique / Antipyrétique",
    "acide acetylsalicylique": "Antalgique / Antiagrégant (Aspirine)",
    "acetylsalicylate de lysine": "Antalgique / Antiagrégant (Aspirine)",
    "tramadol": "Antalgique opioïde (palier 2)",
    "codeine": "Antalgique opioïde (palier 2)",
    "morphine": "Antalgique opioïde fort (palier 3)",
    "fentanyl": "Antalgique opioïde fort (palier 3)",
    "oxycodone": "Antalgique opioïde fort (palier 3)",
    "nefopam": "Antalgique non opioïde",
    "floctafenine": "Antalgique",

    # AINS
    "ibuprofene": "Anti-inflammatoire (AINS)",
    "ketoprofene": "Anti-inflammatoire (AINS)",
    "diclofenac": "Anti-inflammatoire (AINS)",
    "naproxene": "Anti-inflammatoire (AINS)",
    "meloxicam": "Anti-inflammatoire (AINS)",
    "piroxicam": "Anti-inflammatoire (AINS)",
    "tenoxicam": "Anti-inflammatoire (AINS)",
    "indometacine": "Anti-inflammatoire (AINS)",
    "acide tiaprofenique": "Anti-inflammatoire (AINS)",
    "acide mefenamique": "Anti-inflammatoire (AINS)",
    "acide niflumique": "Anti-inflammatoire (AINS)",
    "aceclofenac": "Anti-inflammatoire (AINS)",
    "flurbiprofene": "Anti-inflammatoire (AINS)",
    "dexketoprofene": "Anti-inflammatoire (AINS)",
    "nabumetone": "Anti-inflammatoire (AINS)",
    "etodolac": "Anti-inflammatoire (AINS)",
    "sulindac": "Anti-inflammatoire (AINS)",
    "celecoxib": "Anti-inflammatoire (AINS — Coxib)",
    "etoricoxib": "Anti-inflammatoire (AINS — Coxib)",
    "thiocolchicoside": "Myorelaxant",
    "baclofene": "Myorelaxant",
    "methocarbamol": "Myorelaxant",

    # Antibiotiques
    "amoxicilline": "Antibiotique — Pénicilline",
    "ampicilline": "Antibiotique — Pénicilline",
    "flucloxacilline": "Antibiotique — Pénicilline",
    "oxacilline": "Antibiotique — Pénicilline",
    "cloxacilline": "Antibiotique — Pénicilline",
    "phenoxymethylpenicilline": "Antibiotique — Pénicilline",
    "benzathine benzylpenicilline": "Antibiotique — Pénicilline",
    "piperacilline": "Antibiotique — Pénicilline",
    "azithromycine": "Antibiotique — Macrolide",
    "clarithromycine": "Antibiotique — Macrolide",
    "erythromycine": "Antibiotique — Macrolide",
    "spiramycine": "Antibiotique — Macrolide",
    "roxithromycine": "Antibiotique — Macrolide",
    "josamycine": "Antibiotique — Macrolide",
    "doxycycline": "Antibiotique — Tétracycline",
    "minocycline": "Antibiotique — Tétracycline",
    "lymecycline": "Antibiotique — Tétracycline",
    "tetracycline": "Antibiotique — Tétracycline",
    "gentamicine": "Antibiotique — Aminoside",
    "amikacine": "Antibiotique — Aminoside",
    "tobramycine": "Antibiotique — Aminoside",
    "neomycine": "Antibiotique — Aminoside",
    "metronidazole": "Antibiotique / Antiparasitaire (Imidazolé)",
    "ornidazole": "Antibiotique / Antiparasitaire (Imidazolé)",
    "tinidazole": "Antibiotique / Antiparasitaire (Imidazolé)",
    "secnidazole": "Antibiotique / Antiparasitaire (Imidazolé)",
    "clindamycine": "Antibiotique — Lincosamide",
    "lincomycine": "Antibiotique — Lincosamide",
    "acide fusidique": "Antibiotique (Staphylocoques)",
    "fusidate de sodium": "Antibiotique (Staphylocoques)",
    "fosfomycine": "Antibiotique urinaire",
    "nitrofurantoine": "Antibiotique urinaire",
    "vancomycine": "Antibiotique — Glycopeptide",
    "teicoplanine": "Antibiotique — Glycopeptide",
    "thiamphenicol": "Antibiotique — Phénicolé",
    "rifampicine": "Antituberculeux / Antibiotique",
    "isoniazide": "Antituberculeux",
    "ethambutol": "Antituberculeux",
    "pyrazinamide": "Antituberculeux",

    # Antifongiques & Antiviraux
    "fluconazole": "Antifongique",
    "itraconazole": "Antifongique",
    "voriconazole": "Antifongique",
    "ketoconazole": "Antifongique",
    "econazole": "Antifongique",
    "miconazole": "Antifongique",
    "clotrimazole": "Antifongique",
    "terbinafine": "Antifongique",
    "griseofulvine": "Antifongique",
    "nystatine": "Antifongique",
    "amphotericine b": "Antifongique",
    "ciclopirox": "Antifongique",
    "ciclopirox olamine": "Antifongique",
    "aciclovir": "Antiviral",
    "valaciclovir": "Antiviral",
    "ganciclovir": "Antiviral",
    "oseltamivir": "Antiviral",
    "entecavir": "Antiviral (Hépatite B)",
    "tenofovir": "Antiviral",
    "albendazole": "Antiparasitaire",
    "mebendazole": "Antiparasitaire",
    "flubendazole": "Antiparasitaire",
    "ivermectine": "Antiparasitaire",

    # Gastro-entérologie
    "ranitidine": "Anti-ulcéreux (Anti-H2)",
    "famotidine": "Anti-ulcéreux (Anti-H2)",
    "cimetidine": "Anti-ulcéreux (Anti-H2)",
    "alginate de sodium": "Antireflux / Estomac",
    "sucralfate": "Protecteur gastrique",
    "phloroglucinol": "Antispasmodique digestif",
    "trimebutine": "Antispasmodique digestif",
    "mebeverine": "Antispasmodique digestif",
    "pinaverium": "Antispasmodique digestif",
    "tiemonium": "Antispasmodique digestif",
    "alverine": "Antispasmodique digestif",
    "domperidone": "Antiémétique",
    "metoclopramide": "Antiémétique",
    "metopimazine": "Antiémétique",
    "loperamide": "Antidiarrhéique",
    "racecadotril": "Antidiarrhéique",
    "diosmectite": "Antidiarrhéique / Pansement digestif",
    "saccharomyces boulardii": "Probiotique / Antidiarrhéique",
    "nifuroxazide": "Antiseptique intestinal",
    "lactulose": "Laxatif osmotique",
    "macrogol": "Laxatif osmotique",
    "bisacodyl": "Laxatif stimulant",
    "picosulfate de sodium": "Laxatif stimulant",
    "simeticone": "Antiflatulent / Ballonnements",
    "mesalazine": "Anti-inflammatoire intestinal",
    "acide ursodesoxycholique": "Hépatologie / Voies biliaires",

    # Cardiovasculaire & Coagulation
    "furosemide": "Diurétique",
    "hydrochlorothiazide": "Diurétique",
    "indapamide": "Diurétique",
    "spironolactone": "Diurétique épargneur de potassium",
    "bumetanide": "Diurétique",
    "clopidogrel": "Antiagrégant plaquettaire",
    "ticagrelor": "Antiagrégant plaquettaire",
    "prasugrel": "Antiagrégant plaquettaire",
    "acenocoumarol": "Anticoagulant (AVK)",
    "warfarine": "Anticoagulant (AVK)",
    "fluindione": "Anticoagulant (AVK)",
    "dabigatran": "Anticoagulant oral direct (AOD)",
    "heparine": "Anticoagulant",
    "digoxine": "Cardiotonique / Rythmologie",
    "amiodarone": "Antiarythmique",
    "flecainide": "Antiarythmique",
    "ivabradine": "Cardiologie (Anti-angoreux)",
    "trinitrine": "Anti-angoreux (Dérivé nitré)",
    "isosorbide": "Anti-angoreux (Dérivé nitré)",
    "molsidomine": "Anti-angoreux",
    "nicorandil": "Anti-angoreux",
    "trimetazidine": "Cardiologie",
    "diosmine": "Veinotonique",
    "fenofibrate": "Hypolipémiant — Fibrate",
    "ezetimibe": "Hypolipémiant",
    "diltiazem": "Inhibiteur calcique",
    "verapamil": "Inhibiteur calcique",
    "methyldopa": "Antihypertenseur central",
    "rilmenidine": "Antihypertenseur central",
    "moxonidine": "Antihypertenseur central",
    "prazosine": "Antihypertenseur (Alpha-bloquant)",

    # Diabète & Endocrinologie
    "metformine": "Antidiabétique oral (Biguanide)",
    "glimepiride": "Antidiabétique oral (Sulfamide)",
    "gliclazide": "Antidiabétique oral (Sulfamide)",
    "glibenclamide": "Antidiabétique oral (Sulfamide)",
    "repaglinide": "Antidiabétique oral (Glinide)",
    "acarbose": "Antidiabétique oral",
    "pioglitazone": "Antidiabétique oral",
    "levothyroxine": "Hormone thyroïdienne",
    "levothyroxine sodique": "Hormone thyroïdienne",
    "carbimazole": "Antithyroïdien",
    "thiamazole": "Antithyroïdien",
    "allopurinol": "Antigoutteux",
    "febuxostat": "Antigoutteux",
    "colchicine": "Antigoutteux",

    # Corticoïdes
    "prednisone": "Corticoïde",
    "prednisolone": "Corticoïde",
    "methylprednisolone": "Corticoïde",
    "betamethasone": "Corticoïde",
    "dexamethasone": "Corticoïde",
    "hydrocortisone": "Corticoïde",
    "fluticasone": "Corticoïde (Asthme / ORL / Dermato)",
    "budesonide": "Corticoïde (Asthme / ORL)",
    "beclometasone": "Corticoïde inhalé",
    "mometasone": "Corticoïde (ORL / Dermato)",
    "triamcinolone": "Corticoïde",
    "clobetasol": "Dermocorticoïde",
    "desonide": "Dermocorticoïde",

    # Pneumologie / ORL / Allergie
    "salbutamol": "Bronchodilatateur (Asthme / BPCO)",
    "terbutaline": "Bronchodilatateur (Asthme / BPCO)",
    "formoterol": "Bronchodilatateur (Asthme / BPCO)",
    "salmeterol": "Bronchodilatateur (Asthme / BPCO)",
    "ipratropium": "Bronchodilatateur (Asthme / BPCO)",
    "tiotropium": "Bronchodilatateur (BPCO / Asthme)",
    "montelukast": "Antiasthmatique",
    "theophylline": "Bronchodilatateur",
    "cetirizine": "Antihistaminique H1 (Allergie)",
    "levocetirizine": "Antihistaminique H1 (Allergie)",
    "loratadine": "Antihistaminique H1 (Allergie)",
    "desloratadine": "Antihistaminique H1 (Allergie)",
    "fexofenadine": "Antihistaminique H1 (Allergie)",
    "bilastine": "Antihistaminique H1 (Allergie)",
    "rupatadine": "Antihistaminique H1 (Allergie)",
    "ebastine": "Antihistaminique H1 (Allergie)",
    "hydroxyzine": "Antihistaminique / Anxiolytique",
    "cyproheptadine": "Antihistaminique / Orexigène",
    "ketotifene": "Antihistaminique / Antiallergique",
    "dexchlorpheniramine": "Antihistaminique H1",
    "promethazine": "Antihistaminique H1",
    "carbocisteine": "Mucolytique (Toux grasse)",
    "acetylcysteine": "Mucolytique (Toux grasse)",
    "ambroxol": "Mucolytique (Toux grasse)",
    "bromhexine": "Mucolytique (Toux grasse)",
    "oxomemazine": "Antitussif",
    "dextromethorphane": "Antitussif",
    "helicidine": "Antitussif",

    # Neurologie / Psychiatrie
    "escitalopram": "Antidépresseur (ISRS)",
    "citalopram": "Antidépresseur (ISRS)",
    "sertraline": "Antidépresseur (ISRS)",
    "fluoxetine": "Antidépresseur (ISRS)",
    "paroxetine": "Antidépresseur (ISRS)",
    "fluvoxamine": "Antidépresseur (ISRS)",
    "venlafaxine": "Antidépresseur (IRSN)",
    "duloxetine": "Antidépresseur (IRSN)",
    "mirtazapine": "Antidépresseur",
    "amitriptyline": "Antidépresseur tricyclique",
    "clomipramine": "Antidépresseur tricyclique",
    "alprazolam": "Anxiolytique (Benzodiazépine)",
    "bromazepam": "Anxiolytique (Benzodiazépine)",
    "lorazepam": "Anxiolytique (Benzodiazépine)",
    "diazepam": "Anxiolytique (Benzodiazépine)",
    "clonazepam": "Benzodiazépine / Antiépileptique",
    "prazepam": "Anxiolytique (Benzodiazépine)",
    "clobazam": "Anxiolytique (Benzodiazépine)",
    "zolpidem": "Hypnotique (Sommeil)",
    "zopiclone": "Hypnotique (Sommeil)",
    "olanzapine": "Antipsychotique",
    "risperidone": "Antipsychotique",
    "quetiapine": "Antipsychotique",
    "aripiprazole": "Antipsychotique",
    "amisulpride": "Antipsychotique",
    "sulpiride": "Antipsychotique",
    "haloperidol": "Antipsychotique",
    "chlorpromazine": "Antipsychotique",
    "clozapine": "Antipsychotique",
    "pregabaline": "Antiépileptique / Douleur neuropathique",
    "gabapentine": "Antiépileptique / Douleur neuropathique",
    "lamotrigine": "Antiépileptique",
    "levetiracetam": "Antiépileptique",
    "carbamazepine": "Antiépileptique",
    "oxcarbazepine": "Antiépileptique",
    "valproate de sodium": "Antiépileptique",
    "acide valproique": "Antiépileptique",
    "topiramate": "Antiépileptique / Antimigraineux",
    "lacosamide": "Antiépileptique",
    "phenobarbital": "Antiépileptique",
    "donepezil": "Maladie d'Alzheimer",
    "memantine": "Maladie d'Alzheimer",
    "rivastigmine": "Maladie d'Alzheimer",
    "levodopa": "Antiparkinsonien",
    "pramipexole": "Antiparkinsonien",
    "piribedil": "Antiparkinsonien",
    "betahistine": "Antivertigineux",
    "acetylleucine": "Antivertigineux",

    # Urologie / Dermato / Ophtalmo / Vitamines / Divers
    "tamsulosine": "Urologie — Hypertrophie prostate (Alpha-bloquant)",
    "alfuzosine": "Urologie — Hypertrophie prostate (Alpha-bloquant)",
    "silodosine": "Urologie — Hypertrophie prostate (Alpha-bloquant)",
    "doxazosine": "Urologie / Antihypertenseur (Alpha-bloquant)",
    "finasteride": "Urologie — Hypertrophie prostate",
    "dutasteride": "Urologie — Hypertrophie prostate",
    "solifenacine": "Urologie (Incontinence urinaire)",
    "oxybutynine": "Urologie (Incontinence urinaire)",
    "isotretinoine": "Dermatologie — Acné sévère",
    "adapalene": "Dermatologie — Acné",
    "tretinoine": "Dermatologie — Acné",
    "minoxidil": "Dermatologie (Alopécie)",
    "latanoprost": "Ophtalmologie — Glaucome",
    "travoprost": "Ophtalmologie — Glaucome",
    "bimatoprost": "Ophtalmologie — Glaucome",
    "timolol": "Ophtalmologie — Glaucome / Bêtabloquant",
    "dorzolamide": "Ophtalmologie — Glaucome",
    "brinzolamide": "Ophtalmologie — Glaucome",
    "acide alendronique": "Ostéoporose (Bisphosphonate)",
    "acide risedronique": "Ostéoporose (Bisphosphonate)",
    "acide ibandronique": "Ostéoporose (Bisphosphonate)",
    "acide zoledronique": "Ostéoporose / Oncologie (Bisphosphonate)",
    "fer": "Antianémique (Fer)",
    "acide folique": "Vitamine B9 / Antianémique",
    "calcium": "Minéraux / Os",
    "vitamine d3": "Vitamine D",
    "colecalciferol": "Vitamine D",
    "cyanocobalamine": "Vitamine B12",
    "polyvidone": "Antiseptique local",
    "chlorhexidine": "Antiseptique local",
    "chlorure de sodium": "Soluté de perfusion / Lavage",
    "glucose": "Soluté de perfusion",
    "methotrexate": "Immunosuppresseur / Rhumatologie / Oncologie",
    "lenalidomide": "Oncologie / Hématologie",
    "paclitaxel": "Chimiothérapie (Oncologie)",
    "docetaxel": "Chimiothérapie (Oncologie)",
    "carboplatine": "Chimiothérapie (Oncologie)",
    "oxaliplatine": "Chimiothérapie (Oncologie)",
    "cisplatine": "Chimiothérapie (Oncologie)",
    "gemcitabine": "Chimiothérapie (Oncologie)",
    "irinotecan": "Chimiothérapie (Oncologie)",
    "temozolomide": "Chimiothérapie (Oncologie)",
    "pemetrexed": "Chimiothérapie (Oncologie)",
    "fluorouracile": "Chimiothérapie (Oncologie)",
    "capecitabine": "Chimiothérapie (Oncologie)",
    "cyclophosphamide": "Chimiothérapie (Oncologie)",
    "doxorubicine": "Chimiothérapie (Oncologie)",
    "epirubicine": "Chimiothérapie (Oncologie)",
    "bortezomib": "Oncologie / Hématologie",
    "abiraterone": "Oncologie (Prostate)",
    "bicalutamide": "Oncologie (Prostate)",
    "letrozole": "Oncologie (Hormonothérapie)",
    "anastrozole": "Oncologie (Hormonothérapie)",
    "tamoxifene": "Oncologie (Hormonothérapie)",
}


def _classify_single_component(comp: str) -> str | None:
    if comp in EXACT_FAMILIES:
        return EXACT_FAMILIES[comp]

    # Segments-clés officiels OMS (INN stems)
    if comp.startswith("insuline"):
        return "Insuline (Diabète)"
    if comp.startswith("vaccin"):
        return "Vaccin"
    if comp.startswith("vitamine"):
        return "Vitamines & Minéraux"
    if comp.startswith("cef") or comp.startswith("ceph"):
        return "Antibiotique — Céphalosporine"
    if comp.endswith("prazole"):
        return "Estomac — IPP (Anti-ulcéreux)"
    if comp.endswith("statine"):
        return "Hypolipémiant — Statine"
    if comp.endswith("sartan"):
        return "Antihypertenseur — ARA2 (Sartan)"
    if comp.endswith("pril") or comp.endswith("prilate"):
        return "Antihypertenseur — IEC"
    if comp.endswith("dipine"):
        return "Antihypertenseur — Inhibiteur calcique"
    if comp.endswith("olol"):
        return "Cardiologie — Bêtabloquant"
    if comp.endswith("floxacine"):
        return "Antibiotique — Fluoroquinolone"
    if comp.endswith("cilline"):
        return "Antibiotique — Pénicilline"
    if comp.endswith("peneme") or comp.endswith("penem"):
        return "Antibiotique — Carbapénème"
    if comp.endswith("coxib"):
        return "Anti-inflammatoire (AINS — Coxib)"
    if comp.endswith("conazole"):
        return "Antifongique"
    if comp.endswith("triptan"):
        return "Antimigraineux (Triptan)"
    if comp.endswith("gliptine"):
        return "Antidiabétique oral (Inhibiteur DPP-4)"
    if comp.endswith("gliflozine"):
        return "Antidiabétique oral (Inhibiteur SGLT2)"
    if comp.endswith("glutide"):
        return "Antidiabétique (Analogue GLP-1)"
    if comp.endswith("setron"):
        return "Antiémétique (Sétron)"
    if comp.endswith("afil"):
        return "Urologie — Troubles de l'érection (IPDE5)"
    if comp.endswith("xaban"):
        return "Anticoagulant oral direct (AOD)"
    if comp.endswith("parine"):
        return "Anticoagulant injectable (HBPM)"
    if comp.endswith("caine"):
        return "Anesthésique local"
    if comp.endswith("tidine"):
        return "Anti-ulcéreux (Anti-H2)"
    if comp.endswith("fibrate"):
        return "Hypolipémiant — Fibrate"
    if comp.endswith("mab"):
        return "Biothérapie / Anticorps monoclonal"
    if comp.endswith("nib") or comp.endswith("ciclib"):
        return "Oncologie — Thérapie ciblée"
    if comp.endswith("vir"):
        return "Antiviral"
    if comp.startswith("io") and (comp.endswith("ol") or comp.endswith("ate") or comp.endswith("ide")):
        return "Produit de contraste (Imagerie)"
    return None


def classify_family(substance: str) -> str:
    raw = (substance or "").strip()
    if not raw or raw == "-":
        return ""

    key = canonical_dci_key(raw)
    if not key:
        return ""

    parts = [p.strip() for p in key.split(" + ") if p.strip()]

    # Cas d'associations très fréquentes en officine
    if len(parts) > 1:
        parts_set = set(parts)
        if "amoxicilline" in parts_set and "acide clavulanique" in parts_set:
            return "Antibiotique — Pénicilline + inhibiteur"
        if "sulfamethoxazole" in parts_set and "trimethoprime" in parts_set:
            return "Antibiotique — Sulfamide (Cotrimoxazole)"
        if "spiramycine" in parts_set and "metronidazole" in parts_set:
            return "Antibiotique bucco-dentaire (Association)"
        if "paracetamol" in parts_set and ("codeine" in parts_set or "tramadol" in parts_set):
            return "Antalgique opioïde (palier 2 — Association)"
        if "paracetamol" in parts_set and ("cafeine" in parts_set or "vitamine c" in parts_set or "acide ascorbique" in parts_set):
            return "Antalgique / Antipyrétique (Association)"
        if "paracetamol" in parts_set and "thiocolchicoside" in parts_set:
            return "Antalgique + Myorelaxant"
        if any(p.endswith(("sartan", "pril", "dipine")) for p in parts):
            return "Antihypertenseur — Association fixe"
        if "metformine" in parts_set:
            return "Antidiabétique oral — Association"
        if any(p in ("fluticasone", "budesonide", "beclometasone") for p in parts) and any(
            p in ("salmeterol", "formoterol") for p in parts
        ):
            return "Asthme / BPCO — Association inhalée"
        if "fer" in parts_set and ("acide folique" in parts_set or "vitamine b9" in parts_set):
            return "Antianémique (Fer + Acide folique)"
        if "calcium" in parts_set and any("vitamine d" in p or "colecalciferol" in p for p in parts):
            return "Calcium + Vitamine D"

        # Sinon on classe selon le premier principe actif identifié
        for p in parts:
            fam = _classify_single_component(p)
            if fam:
                return f"{fam} (Association)"
        return ""

    return _classify_single_component(parts[0]) or ""


# Marques étrangères / usuelles très fréquentes sur ordonnance (ex. France)
# absentes sous ce nom exact de l'AMMPS Maroc -> renvoie vers la molécule officielle.
FOREIGN_BRAND_ALIASES: dict[str, dict[str, str]] = {
    "dafalgan": {"label": "Dafalgan", "dci": "PARACETAMOL"},
    "panadol": {"label": "Panadol", "dci": "PARACETAMOL"},
    "spasfon": {"label": "Spasfon", "dci": "PHLOROGLUCINOL"},
    "mopral": {"label": "Mopral", "dci": "OMEPRAZOLE"},
    "inexium": {"label": "Inexium", "dci": "ESOMEPRAZOLE"},
    "eupantol": {"label": "Eupantol", "dci": "PANTOPRAZOLE"},
    "inipomp": {"label": "Inipomp", "dci": "PANTOPRAZOLE"},
    "tahor": {"label": "Tahor", "dci": "ATORVASTATINE"},
    "crestor": {"label": "Crestor", "dci": "ROSUVASTATINE"},
    "zocor": {"label": "Zocor", "dci": "SIMVASTATINE"},
    "amlor": {"label": "Amlor", "dci": "AMLODIPINE"},
    "plavix": {"label": "Plavix", "dci": "CLOPIDOGREL"},
    "kardegic": {"label": "Kardégic", "dci": "ACETYLSALICYLATE DE LYSINE"},
    "aspegic": {"label": "Aspégic", "dci": "ACETYLSALICYLATE DE LYSINE"},
    "previscan": {"label": "Préviscan (AVK France)", "dci": "ACENOCOUMAROL"},
    "coumadine": {"label": "Coumadine (AVK)", "dci": "ACENOCOUMAROL"},
    "zyrtec": {"label": "Zyrtec", "dci": "CETIRIZINE"},
    "xyzall": {"label": "Xyzall", "dci": "LEVOCETIRIZINE"},
    "aerius": {"label": "Aerius", "dci": "DESLORATADINE"},
    "clarityne": {"label": "Clarityne", "dci": "LORATADINE"},
    "clamoxyl": {"label": "Clamoxyl", "dci": "AMOXICILLINE"},
    "nurofen": {"label": "Nurofen", "dci": "IBUPROFENE"},
    "advil": {"label": "Advil", "dci": "IBUPROFENE"},
    "spifen": {"label": "Spifen", "dci": "IBUPROFENE"},
    "voltarene": {"label": "Voltarène", "dci": "DICLOFENAC"},
    "profenid": {"label": "Profénid", "dci": "KETOPROFENE"},
    "solupred": {"label": "Solupred", "dci": "PREDNISOLONE"},
    "cortancyl": {"label": "Cortancyl", "dci": "PREDNISONE"},
    "celestene": {"label": "Célestène", "dci": "BETAMETHASONE"},
    "ventoline": {"label": "Ventoline", "dci": "SALBUTAMOL"},
    "glucophage": {"label": "Glucophage", "dci": "METFORMINE"},
    "stagid": {"label": "Stagid", "dci": "METFORMINE"},
    "diamicron": {"label": "Diamicron", "dci": "GLICLAZIDE"},
    "amarel": {"label": "Amarel", "dci": "GLIMEPIRIDE"},
    "levothyrox": {"label": "Lévothyrox", "dci": "LEVOTHYROXINE"},
    "imodium": {"label": "Imodium", "dci": "LOPERAMIDE"},
    "smecta": {"label": "Smecta", "dci": "DIOSMECTITE"},
    "motilium": {"label": "Motilium", "dci": "DOMPERIDONE"},
    "primperan": {"label": "Primpéran", "dci": "METOCLOPRAMIDE"},
    "vogalene": {"label": "Vogalène", "dci": "METOPIMAZINE"},
    "gaviscon": {"label": "Gaviscon", "dci": "ALGINATE DE SODIUM"},
    "forlax": {"label": "Forlax", "dci": "MACROGOL"},
    "duphalac": {"label": "Duphalac", "dci": "LACTULOSE"},
    "lasilix": {"label": "Lasilix", "dci": "FUROSEMIDE"},
    "triatec": {"label": "Triatec", "dci": "RAMIPRIL"},
    "coversyl": {"label": "Coversyl", "dci": "PERINDOPRIL"},
    "cozaar": {"label": "Cozaar", "dci": "LOSARTAN"},
    "aprovel": {"label": "Aprovel", "dci": "IRBESARTAN"},
    "tareg": {"label": "Tareg", "dci": "VALSARTAN"},
    "exforge": {"label": "Exforge", "dci": "AMLODIPINE // VALSARTAN"},
    "detensiel": {"label": "Détensiel", "dci": "BISOPROLOL"},
    "cardensiel": {"label": "Cardensiel", "dci": "BISOPROLOL"},
    "avlocardyl": {"label": "Avlocardyl", "dci": "PROPRANOLOL"},
    "xarelto": {"label": "Xarelto", "dci": "RIVAROXABAN"},
    "eliquis": {"label": "Eliquis", "dci": "APIXABAN"},
    "lovenox": {"label": "Lovenox", "dci": "ENOXAPARINE"},
    "zithromax": {"label": "Zithromax", "dci": "AZITHROMYCINE"},
    "zeclar": {"label": "Zeclar", "dci": "CLARITHROMYCINE"},
    "ciflox": {"label": "Ciflox", "dci": "CIPROFLOXACINE"},
    "tavanic": {"label": "Tavanic", "dci": "LEVOFLOXACINE"},
    "oroken": {"label": "Oroken", "dci": "CEFIXIME"},
    "rocephine": {"label": "Rocéphine", "dci": "CEFTRIAXONE"},
    "flagyl": {"label": "Flagyl", "dci": "METRONIDAZOLE"},
    "bactrim": {"label": "Bactrim", "dci": "SULFAMETHOXAZOLE // TRIMETHOPRIME"},
    "lyrica": {"label": "Lyrica", "dci": "PREGABALINE"},
    "neurontin": {"label": "Neurontin", "dci": "GABAPENTINE"},
    "depakine": {"label": "Dépakine", "dci": "VALPROATE DE SODIUM"},
    "tegretol": {"label": "Tégrétol", "dci": "CARBAMAZEPINE"},
    "keppra": {"label": "Keppra", "dci": "LEVETIRACETAM"},
    "seroplex": {"label": "Seroplex", "dci": "ESCITALOPRAM"},
    "deroxat": {"label": "Deroxat", "dci": "PAROXETINE"},
    "prozac": {"label": "Prozac", "dci": "FLUOXETINE"},
    "zoloft": {"label": "Zoloft", "dci": "SERTRALINE"},
    "effexor": {"label": "Effexor", "dci": "VENLAFAXINE"},
    "xanax": {"label": "Xanax", "dci": "ALPRAZOLAM"},
    "lexomil": {"label": "Lexomil", "dci": "BROMAZEPAM"},
    "temesta": {"label": "Témesta", "dci": "LORAZEPAM"},
    "stilnox": {"label": "Stilnox", "dci": "ZOLPIDEM"},
    "imovane": {"label": "Imovane", "dci": "ZOPICLONE"},
    "zyloric": {"label": "Zyloric", "dci": "ALLOPURINOL"},
    "tardyferon": {"label": "Tardyferon", "dci": "FER"},
    "uvedose": {"label": "Uvedose", "dci": "VITAMINE D3"},
    "omexel": {"label": "Omexel / Omix", "dci": "TAMSULOSINE"},
    "josir": {"label": "Josir", "dci": "TAMSULOSINE"},
    "xatral": {"label": "Xatral", "dci": "ALFUZOSINE"},
    "seretide": {"label": "Sérétide", "dci": "FLUTICASONE // SALMETEROL"},
    "symbicort": {"label": "Symbicort", "dci": "BUDESONIDE // FORMOTEROL"},
    "lantus": {"label": "Lantus", "dci": "INSULINE GLARGINE"},
}
