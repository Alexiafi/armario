import json
import os
import base64
from openai import OpenAI
import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv

# CLIENTE OPENAI (usa la API KEY desde el sistema o .env)
load_dotenv()
client = OpenAI()

# --- Inicializar la base de datos vectorial persistente ---

chroma_client = chromadb.PersistentClient(
    path="../chroma_db"     # carpeta donde se guardará la DB
)

collection = chroma_client.get_or_create_collection(
    name="armario"
)

# Cargar las prendas desde el JSON 

ruta_prendas = os.path.join("..", "datos", "prendas.json")

with open(ruta_prendas, "r", encoding="utf-8") as f:
    prendas = json.load(f)

print("Iniciando ingesta de prendas...")

# 4) Recorrer cada prenda, crear embedding de TEXTO y guardarlo
for prenda in prendas:
    # Construimos un texto rico con toda la info de la prenda
    texto_prenda = (
        f"Nombre: {prenda['nombre']}. "
        f"Descripción: {prenda['descripcion']}. "
        f"Categoría: {prenda['categoria']}. "
        f"Color: {', '.join(prenda['color'])}. "
        f"Material: {', '.join(prenda['material'])}. "
        f"Estilo: {', '.join(prenda['estilo'])}. "
        f"Temporada: {', '.join(prenda['temporada'])}. "
        f"Ocasiones: {', '.join(prenda['ocasiones'])}. "
        f"Formalidad: {', '.join(prenda['formalidad'])}. "
        f"Nombre de archivo de imagen: {prenda['imagen']}."
    )

    # Pedimos embedding de TEXTO (nada de imagen aquí)
    response = client.embeddings.create(
        model="text-embedding-3-large",
        input=texto_prenda
    )

    vector = response.data[0].embedding

    # Guardamos en la colección (ID + vector + metadata completa)
    metadata_limpia = {}
    for clave, valor in prenda.items():
        if isinstance(valor,list):
            metadata_limpia[clave] = ", ".join(valor)
        else:
            metadata_limpia[clave] = valor

    collection.add(
        ids=[prenda["id"]],
        embeddings=[vector],
        metadatas=[metadata_limpia]
    )

    print(f"✔️ Prenda añadida: {prenda['nombre']}")

print("✅ Ingesta finalizada.")
print(f"📦 Total de prendas en la colección: {collection.count()}")
print("📁 Base de datos guardada en ../chroma_db")