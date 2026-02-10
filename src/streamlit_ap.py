import os
import streamlit as st

from query import buscar_prendas, generar_outfits, ruta_imagen


# ------------------------------
# Estilo (CSS)
# ------------------------------
def inject_css():
    st.markdown(
        """
        <style>
        /* Página */
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1100px;
        }

        /* Títulos */
        h1, h2, h3 { letter-spacing: -0.02em; }

        /* Cards */
        .card {
            border: 1px solid rgba(255,255,255,0.10);
            background: rgba(255,255,255,0.04);
            border-radius: 18px;
            padding: 16px 16px;
            margin-bottom: 14px;
        }

        .muted {
            opacity: 0.75;
            font-size: 0.95rem;
        }

        /* Separadores suaves */
        .soft-hr {
            border: none;
            height: 1px;
            background: rgba(255,255,255,0.12);
            margin: 10px 0 6px 0;
        }

        /* Botón */
        div.stButton > button {
            border-radius: 12px;
            padding: 0.6rem 1rem;
            font-weight: 600;
        }

        /* Inputs */
        div[data-baseweb="input"] input {
            border-radius: 12px;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            border-right: 1px solid rgba(255,255,255,0.08);
        }
        </style>
        """,
        unsafe_allow_html=True
    )


# ------------------------------
# Sidebar (branding)
# ------------------------------
def render_sidebar():
    #st.sidebar.markdown("## ARCHIVE.")
    #st.sidebar.markdown('<div class="muted">Your wardrobe is your next fortune.</div>', unsafe_allow_html=True)

    img_path = os.path.join("..", "assets", "archive.jpeg")
    if os.path.exists(img_path):
        st.sidebar.image(img_path, use_container_width=True)
    else:
        st.sidebar.info("No encuentro la imagen. Ponla en: ../assets/archive.jpeg")

    st.sidebar.markdown("<hr class='soft-hr'/>", unsafe_allow_html=True)

    st.sidebar.markdown("### Modo")
    modo = st.sidebar.radio(
        "¿Qué quieres ver?",
        ["Outfits (recomendación)", "Prendas (búsqueda)"],
        index=0,
        label_visibility="collapsed",
    )

    st.sidebar.markdown("Preferencias")
    preset = st.sidebar.selectbox(
        "Atajo de ocasión",
        ["Sin atajo", "Fiesta", "Trabajo", "Casual (café/cine)", "Deporte (gym)"],
        index=0
    )

    st.sidebar.markdown("<hr class='soft-hr'/>", unsafe_allow_html=True)
    st.sidebar.markdown("Consejos")
    st.sidebar.markdown(
        "- Prueba: “me voy de fiesta”, “café con amigas”, “gym”.\n"
        "- Cuantos más datos claros (ocasión, formalidad), mejor.\n"
    )

    return modo, preset


# ------------------------------
# UI helpers
# ------------------------------
def chip(text):
    return f"<span style='display:inline-block;padding:6px 10px;border-radius:999px;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.10);margin-right:8px;margin-bottom:8px;font-size:0.9rem;'>{text}</span>"


def render_prenda_card(prenda):
    nombre = prenda.get("nombre", "Sin nombre")
    categoria = prenda.get("categoria", "—")
    color = prenda.get("color", "—")
    estilo = prenda.get("estilo", "—")
    formalidad = prenda.get("formalidad", "—")
    ocasiones = prenda.get("ocasiones", "—")
    temporada = prenda.get("temporada", "—")

    # Card container
    st.markdown("<div class='card'>", unsafe_allow_html=True)

    cols = st.columns([1, 1.6], gap="large")

    # Imagen
    with cols[0]:
        img_name = prenda.get("imagen")
        if img_name:
            img_path = os.path.join("..", "datos", "imagenes", img_name)
            if os.path.exists(img_path):
                st.image(img_path, use_container_width=True)
            else:
                st.caption(f"No encuentro imagen: {img_path}")
        else:
            st.caption("Sin imagen")

    # Meta
    with cols[1]:
        st.markdown(f"### {nombre}")
        st.markdown(
            chip(f"Categoría: {categoria}") +
            chip(f"Formalidad: {formalidad}"),
            unsafe_allow_html=True
        )

        # Muestra chips de forma amigable aunque vengan como lista/string
        def fmt(v):
            if isinstance(v, list):
                return ", ".join(v)
            return str(v)

        st.markdown(
            f"<div class='muted'>Color: {fmt(color)} · Estilo: {fmt(estilo)}</div>",
            unsafe_allow_html=True
        )
        st.markdown(
            f"<div class='muted'>Ocasiones: {fmt(ocasiones)} · Temporada: {fmt(temporada)}</div>",
            unsafe_allow_html=True
        )

    st.markdown("</div>", unsafe_allow_html=True)


def render_outfit(outfit, idx):
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown(f"## Outfit {idx}")

    piezas = outfit.get("piezas", [])

    # Grid de 3 columnas
    cols = st.columns(3, gap="large")
    for i, p in enumerate(piezas):
        with cols[i % 3]:
            st.markdown(f"**{p.get('nombre', 'Sin nombre')}**")

            # Ruta imagen desde query.py (si existe)
            try:
                img = ruta_imagen(p)
                if os.path.exists(img):
                    st.image(img, use_container_width=True)
                else:
                    st.caption("Sin imagen")
            except Exception:
                # fallback
                img_name = p.get("imagen")
                if img_name:
                    img_path = os.path.join("..", "datos", "imagenes", img_name)
                    if os.path.exists(img_path):
                        st.image(img_path, use_container_width=True)

            st.caption(f"{p.get('categoria','—')} · {p.get('formalidad','—')}")

    st.markdown("</div>", unsafe_allow_html=True)


# ------------------------------
# App
# ------------------------------
def main():
    st.set_page_config(page_title="ARCHIVE: Mi armario inteligente", layout="wide")
    inject_css()

    modo, preset = render_sidebar()

    st.title("ARCHIVE")
    st.markdown("<div class='muted'>Busca prendas o genera outfits con tu armario.</div>", unsafe_allow_html=True)
    st.write("")

    colA, colB = st.columns([2.2, 1], gap="large")

    with colA:
        pregunta = st.text_input(
            "¿Qué planes tienes?",
            placeholder="Ej: Me voy de fiesta, ¿qué me pongo?"
        )

    with colB:
        num_resultados = st.slider("Máximo a mostrar", min_value=1, max_value=10, value=5)

    # Aplica preset si el usuario eligió uno
    preset_map = {
        "Fiesta": "Me voy de fiesta",
        "Trabajo": "Outfit trabajo",
        "Casual (café/cine)": "Outfit para café",
        "Deporte (gym)": "Me voy al gym",
    }
    if preset != "(sin atajo)" and not pregunta:
        pregunta = preset_map.get(preset, pregunta)

    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        buscar = st.button("Buscar", use_container_width=True)
    with c2:
        limpiar = st.button("Limpiar", use_container_width=True)
    with c3:
        st.markdown("<div class='muted'>Tip: si no salen outfits, suele faltar calzado/ropa adecuada para esa ocasión.</div>", unsafe_allow_html=True)

    if limpiar:
        st.experimental_rerun()

    if buscar and pregunta:
        if modo.startswith("Outfits"):
            outfits = generar_outfits(pregunta, k=min(3, num_resultados))

            if not outfits:
                st.warning("No he encontrado outfits adecuados para esa descripción.")
            else:
                for idx, outfit in enumerate(outfits, start=1):
                    render_outfit(outfit, idx)

        else:
            prendas = buscar_prendas(pregunta, n=num_resultados)

            if not prendas:
                st.warning("No he encontrado prendas que encajen con esa descripción.")
            else:
                for p in prendas:
                    render_prenda_card(p)


if __name__ == "__main__":
    main()
