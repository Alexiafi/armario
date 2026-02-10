import os
from dotenv import load_dotenv
from openai import OpenAI
import chromadb

# ------------------------------
# 1) Setup
# ------------------------------
load_dotenv()
client = OpenAI()

chroma_client = chromadb.PersistentClient(path="../chroma_db")
collection = chroma_client.get_or_create_collection(name="armario")

# ------------------------------
# 2) Embeddings
# ------------------------------
def embed_text(texto: str):
    r = client.embeddings.create(
        model="text-embedding-3-large",
        input=texto
    )
    return r.data[0].embedding

# ------------------------------
# 3) Normalización de metadatos
#    (porque a veces vienen como list, a veces como "a, b")
# ------------------------------
def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        # "a, b, c" -> ["a","b","c"]
        parts = [p.strip() for p in value.split(",")]
        return [p for p in parts if p]
    return [str(value).strip()]

FORMALIDAD_RANK = {"baja": 1, "media": 2, "alta": 3}

def formalidad_max(prenda):
    vals = as_list(prenda.get("formalidad"))
    if not vals:
        return None
    # si el JSON tiene ["baja","media"], nos quedamos con la más alta
    vals = [v.lower() for v in vals]
    best = None
    best_rank = -1
    for v in vals:
        r = FORMALIDAD_RANK.get(v, -1)
        if r > best_rank:
            best_rank = r
            best = v
    return best

def normalizar_prenda(p):
    # Crea una copia "normalizada" para que filtros y outfits funcionen siempre
    q = dict(p)
    q["color"] = [c.lower() for c in as_list(p.get("color"))]
    q["estilo"] = [e.lower() for e in as_list(p.get("estilo"))]
    q["ocasiones"] = [o.lower() for o in as_list(p.get("ocasiones"))]
    q["temporada"] = [t.lower() for t in as_list(p.get("temporada"))]
    q["formalidad"] = formalidad_max(p)  # string: "baja/media/alta"
    q["categoria"] = str(p.get("categoria", "")).lower().strip()
    q["nombre"] = str(p.get("nombre", "")).strip()
    q["imagen"] = str(p.get("imagen", "")).strip()
    return q

# ------------------------------
# 4) Interpretar intención (reglas simples, robustas)
# ------------------------------
def detectar_intencion(pregunta: str):
    q = pregunta.lower()

    # ocasión
    if any(w in q for w in ["fiesta", "discoteca", "noche", "evento", "cumple", "boda"]):
        occasion = "fiesta"
    elif any(w in q for w in ["trabajo", "oficina", "reunión", "corporativo", "business"]):
        occasion = "trabajo"
    elif any(w in q for w in ["correr", "run", "gym", "entrenar", "deporte"]):
        occasion = "deporte"
    else:
        # café, diario, casual…
        if any(w in q for w in ["café", "cafe", "casual", "diario", "finde", "día a día", "amigas"]):
            occasion = "casual"
        else:
            occasion = "cualquiera"

    # restricción de color (si aparece)
    colores = ["negro", "blanco", "beige", "marron", "marrón", "gris", "azul", "rojo", "verde", "rosa", "burdeos"]
    color = None
    for c in colores:
        if c in q:
            color = "marrón" if c == "marron" else c
            break

    # nivel deseado por palabras
    if any(w in q for w in ["muy elegante", "formal", "arreglado", "evento"]):
        target_formalidad = "alta"
    elif any(w in q for w in ["casual", "café", "diario", "informal"]):
        target_formalidad = "baja"
    else:
        target_formalidad = None

    return {
        "occasion": occasion,
        "color": (color.lower() if color else None),
        "target_formalidad": target_formalidad
    }

# ------------------------------
# 5) Filtros fuertes (lo importante)
# ------------------------------
def cumple_color(p, color):
    if not color:
        return True
    return color in p["color"]

def cumple_ocasion(p, occasion):
    if occasion == "cualquiera":
        return True

    # mapeo de sinónimos: tu JSON tiene "trabajo", el sistema entiende "trabajo"
    oc = p["ocasiones"]

    if occasion == "fiesta":
        # fiesta debe estar explícito o ser claramente noche/evento
        return any(x in oc for x in ["fiesta", "noche", "evento"])
    if occasion == "trabajo":
        return any(x in oc for x in ["trabajo", "oficina", "reunión", "trabajo_formal"])
    if occasion == "deporte":
        return "deporte" in oc
    if occasion == "casual":
        return any(x in oc for x in ["casual", "diario", "café", "cafe", "finde"])
    return True

def cumple_formalidad(p, occasion, target_formalidad):
    f = p.get("formalidad")

    # reglas “estilista”, no “semánticas”:
    if occasion == "fiesta":
        # NO queremos zapatillas aunque sean “elegantes”
        return f == "alta"
    if occasion == "deporte":
        return f in ["baja", "media"]  # y además ocasión deporte ya filtra
    if occasion == "casual":
        # casual normalmente excluye "alta"
        return f in ["baja", "media"]
    if occasion == "trabajo":
        # trabajo puede ser media/alta
        return f in ["media", "alta"]

    # si el usuario pide explícito
    if target_formalidad:
        return f == target_formalidad

    return True

# ------------------------------
# 6) Búsqueda base (RAG)
# ------------------------------
def buscar_prendas(pregunta: str, n: int = 30):
    intent = detectar_intencion(pregunta)
    emb = embed_text(pregunta)

    res = collection.query(query_embeddings=[emb], n_results=n)
    raw = res.get("metadatas", [[]])[0] or []
    prendas = [normalizar_prenda(p) for p in raw]

    # filtros fuertes
    prendas = [p for p in prendas if cumple_color(p, intent["color"])]
    prendas = [p for p in prendas if cumple_ocasion(p, intent["occasion"])]
    prendas = [p for p in prendas if cumple_formalidad(p, intent["occasion"], intent["target_formalidad"])]

    return prendas

# ------------------------------
# 7) Generador de OUTFITS (lo “brutal”)
# ------------------------------
# Mapeo simple de categorías a rol (lo puedes ampliar mañana)
ROLE_MAP = {
    # tops
    "camiseta": "top", "top": "top", "blusa": "top", "body": "top", "jersey": "top",
    # bottoms
    "pantalon": "bottom", "pantalón": "bottom", "vaquero": "bottom", "falda": "bottom", "short": "bottom",
    # outerwear
    "blazer": "outerwear", "americana": "outerwear", "chaqueta": "outerwear", "abrigo": "outerwear",
    # dresses
    "vestido": "dress", "mono": "dress",
    # shoes
    "zapatillas": "shoes", "tacones": "shoes", "botas": "shoes", "sandalias": "shoes", "zapatos": "shoes",
}

def rol(prenda):
    c = prenda.get("categoria", "")
    return ROLE_MAP.get(c, "other")

NEUTROS = {"negro", "blanco", "beige", "gris", "marrón", "camel"}

def score_colores(prendas):
    # score simple: neutros combinan con casi todo
    colores = set()
    for p in prendas:
        for c in p.get("color", []):
            colores.add(c)
    if not colores:
        return 0

    # si todos neutros, muy bien
    if all(c in NEUTROS for c in colores):
        return 3
    # si mezcla neutro + 1 color fuerte, bien
    if any(c in NEUTROS for c in colores) and len(colores) <= 3:
        return 2
    # demasiados colores distintos
    if len(colores) >= 4:
        return -1
    return 1

def generar_outfits(pregunta: str, k: int = 3):
    intent = detectar_intencion(pregunta)
    candidatas = buscar_prendas(pregunta, n=60)

    tops = [p for p in candidatas if rol(p) == "top"]
    bottoms = [p for p in candidatas if rol(p) == "bottom"]
    outers = [p for p in candidatas if rol(p) == "outerwear"]
    dresses = [p for p in candidatas if rol(p) == "dress"]
    shoes = [p for p in candidatas if rol(p) == "shoes"]

    # Reglas de ocasión para calzado (clave para evitar “Nike en fiesta”)
    if intent["occasion"] == "fiesta":
        shoes = [s for s in shoes if s.get("formalidad") == "alta"]
    if intent["occasion"] == "casual":
        shoes = [s for s in shoes if s.get("formalidad") in ["baja", "media"]]

    outfits = []

    # 1) Outfit con vestido
    for d in dresses[:20]:
        for s in shoes[:20]:
            piezas = [d, s]
            # si hay outerwear compatible, añade
            if outers:
                piezas = [d, outers[0], s]
            score = score_colores(piezas)
            outfits.append({"piezas": piezas, "score": score})

    # 2) Outfit top + bottom + shoes (+ outer)
    for t in tops[:20]:
        for b in bottoms[:20]:
            for s in shoes[:20]:
                piezas = [t, b, s]
                if outers:
                    piezas = [t, b, outers[0], s]
                score = score_colores(piezas)
                outfits.append({"piezas": piezas, "score": score})

    # ordenar por score y devolver top k
    outfits.sort(key=lambda x: x["score"], reverse=True)
    return outfits[:k]

# ------------------------------
# 8) Utilidad para ruta de imagen
# ------------------------------
def ruta_imagen(prenda):
    return os.path.abspath(os.path.join("..", "datos", "imagenes", prenda["imagen"]))

# CLI rápido
if __name__ == "__main__":
    q = input("Pregunta: ")
    print("\n--- PRENDAS ---")
    prendas = buscar_prendas(q, n=30)
    for p in prendas[:10]:
        print(f"- {p['nombre']} ({p.get('categoria')}) [{p.get('formalidad')}] -> {ruta_imagen(p)}")

    print("\n--- OUTFITS ---")
    outs = generar_outfits(q, k=3)
    for i, o in enumerate(outs, 1):
        print(f"\nOutfit {i} (score={o['score']}):")
        for p in o["piezas"]:
            print(f"  • {p['nombre']} ({p.get('categoria')}) -> {ruta_imagen(p)}")
