
import streamlit as st
from google import genai
from google.genai import types
from pydantic import BaseModel
from PIL import Image
import os

# 1. CONFIGURAÇÃO DA PÁGINA WEB
st.set_page_config(page_title="Contador de Entregas", page_icon="📦", layout="centered")

# --- TRAVA DE ACESSO ---
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if not st.session_state.autenticado:
    st.title("🔒 Acesso Restrito")
    codigo = st.text_input("Digite seu código de acesso:", type="password")
    
    if st.button("Entrar"):
        # Puxa a lista de códigos permitidos lá dos Secrets
        codigos_validos = st.secrets.get("CODIGOS_ACESSO", [])
        if codigo in codigos_validos:
            st.session_state.autenticado = True
            st.rerun()
        else:
            st.error("Código inválido. Fale com o administrador.")
    
    st.stop()  # Para a execução aqui se não estiver logado
st.title("📦 Contador de Entregas")
st.write("Tire uma foto da folha no padrão: **R30: 201 (2) / 203**")

# 2. MOLDE DA RESPOSTA (SCHEMA)
class Entrega(BaseModel):
    casa: str
    quantidade: int

class Rua(BaseModel):
    rua: str
    entregas: list[Entrega]

class FolhaEntregas(BaseModel):
    ruas: list[Rua]

# 3. INSTRUÇÕES PARA A IA
PROMPT = """
Analise a foto desta folha de anotações de entregas manuscrita.
O padrão de escrita funciona assim:
- Cada linha começa com a letra 'R' e o número da rua, seguido de dois pontos (ex: R30:).
- Após os dois pontos, vêm os números das casas separados por barra '/' (ex: 201 (2) / 203).
- Se houver um número entre parênteses na frente da casa, ex: 201 (2), essa é a quantidade de entregas naquela casa (retorne 2).
- Se NÃO houver parênteses na frente da casa, ex: 203, significa que foi apenas 1 entrega (retorne 1).

Ignore eventuais rasuras riscadas e extraia todas as ruas, casas e quantidades exatamente como estão na folha.
"""

# 4. INTERFACE PARA ENVIAR A FOTO
arquivo_foto = st.file_uploader("Enviar foto da folha", type=["jpg", "jpeg", "png"])

if arquivo_foto is not None:
    imagem = Image.open(arquivo_foto)
    st.image(imagem, caption="Foto enviada", use_container_width=True)

    if st.button("Contar Entregas", type="primary", use_container_width=True):
        with st.spinner("Lendo anotações e somando..."):
            try:
                # 5. CHAMADA PARA A API DO GEMINI
                api_key = os.getenv("GEMINI_API_KEY") or st.secrets.get("GEMINI_API_KEY")
                client = genai.Client(api_key=api_key)

                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=[PROMPT, imagem],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=FolhaEntregas,
                        temperature=0.0,
                    ),
                )

                # Converte o texto JSON da IA em objetos Python
                dados = FolhaEntregas.model_validate_json(response.text)

                # 6. SOMA E EXIBIÇÃO DO RESULTADO
                total_geral = 0
                detalhes_texto = []

                for r in dados.ruas:
                    total_rua = 0
                    casas_texto = []

                    for e in r.entregas:
                        total_rua += e.quantidade
                        casas_texto.append(f"Casa {e.casa} ({e.quantidade})")

                    total_geral += total_rua
                    detalhes_texto.append(f"**{r.rua}** — Total: **{total_rua}**\n* {', '.join(casas_texto)}")

                st.success(f"### Total Geral: {total_geral} entregas")

                with st.expander("Ver lista detalhada para conferência"):
                    for item in detalhes_texto:
                        st.markdown(item)

            except Exception as e:
                st.error(f"Erro ao processar a imagem: {e}")