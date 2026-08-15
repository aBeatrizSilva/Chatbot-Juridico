# =================================
# 1. IMPORTAÇÕES
# =================================

from annotated_types import doc
import os
import streamlit as st

from dotenv import load_dotenv

# Loaders e chunking
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Embeddings e LLM
from langchain_openai import OpenAIEmbeddings, ChatOpenAI

# Vector Store
from langchain_community.vectorstores import Chroma

# Prompt
from langchain_core.prompts import PromptTemplate

# Importa as funções do backend
from backend import buscar_dados_cliente, consultar_api_processo

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

# Obtém a chave de API
api_key = os.getenv("OPENAI_API_KEY")

# =================================
# 2. CONFIGURAÇÕES GERAIS
# =================================
# Diretório do banco vetorial
PERSIST_DIRECTORY = "./chroma_rh"

# Modelo de embeddings
EMBEDDING_MODEL = "text-embedding-3-small"

# Modelo de linguagem
LLM_MODEL = "gpt-4o-mini"

# =================================
# 3. LEITURA DOS DOCUMENTOS
# =================================

@st.cache_data
def carregar_documentos():
    """Carrega os documentos jurídicos da pasta"""
    caminhos = [
        "documentos/glossario-juridico.pdf",
        "documentos/cliente-juridico.xlsx",
        "documentos/processo-juridico.json",
    ]

    documentos = []
    for caminho in caminhos:
        # Carrega apenas arquivos PDF usando o PyPDFLoader
        if caminho.endswith(".pdf"):
            loader = PyPDFLoader(caminho)
            docs = loader.load()
            for doc in docs:
                doc.metadata["documento"] = caminho
            documentos.extend(docs)
    return documentos

# =================================
# 4. CHUKING
# =================================   

def gerar_chunks(documentos):
    """Divide os documentos em chunks semânticos"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size= 800,
        chunk_overlap=150
    )
    return splitter.split_documents(documentos)

# =================================
# 5. ENRIQUECIMENTO COM METADADOS
# =================================

@st.cache_resource
def enriquecer_chunks(_chunks):
    """Cria ou carrega o banco vetorial.
    O parâmetro _chunks não entra no hash do cache."""

    embeddings = OpenAIEmbeddings(
        openai_api_key = api_key,
        model = EMBEDDING_MODEL
    )

    # CHROMA cria o vector store aq 
    vectorstore = Chroma.from_documents( 
        documents=_chunks,
        embedding=embeddings,
        persist_directory=PERSIST_DIRECTORY
    )
    return vectorstore
    
# =================================
# 7. RERANKING
# =================================

def rerank_documentos(pergunta, documentos, llm):
    """
    Reordena os documentos recuperados com base na relevância
    usando o próprio LLM (reranking semântico)
    """
    prompt_reranking = PromptTemplate(
        input_variables=["pergunta", "texto"],
        template ="""Dado a seguinte pergunta e o trecho de um documento, avalie a relevância do trecho para responder à pergunta.
                        Responda APENAS com um número de 0 a 10, onde 0 significa totalmente irrelevante e 10 significa extremamente relevante. Não escreva mais nada.

                        Pergunta: {pergunta}
                        Trecho: {texto}

                        Relevância (0-10):""",
    )

    documentos_com_score = []
    for doc in documentos: 
        score = llm.invoke(
            prompt_reranking.format(
                pergunta=pergunta,
                texto=doc.page_content
            )
        ).content

        try:
            score = float(score)
        except:
            score = 0
        documentos_com_score.append((score, doc))
    
    #Ordena do mais relevante para o menos relevante
    documentos_ordenados = sorted (
        documentos_com_score,
        key=lambda x: x[0],
        reverse=True
    )
    return [doc for _, doc in documentos_ordenados]

# =================================
# 8. PIPELINE RAG COMPLETO
# =================================

def responder_pergunta(pergunta, vectorstore, dados_cliente_excel, dados_api_json):
    """
        Pipeline completa:
        - Recuperar
        - Rerank
        - Gerar resposta
    """
    #LLM
    llm = ChatOpenAI(model=LLM_MODEL, temperature=0)

    #Recuperação inicial (top-k mais alto)
    documentos_recuperados = vectorstore.similarity_search(pergunta,k=8)

    #Reranking
    documentos_rerankeados = rerank_documentos(pergunta, documentos_recuperados, llm)

    #Selecionar os melhores
    contexto_final = documentos_rerankeados[:4]

    # Extrai apenas o texto dos documentos selecionados para o contexto do LLM
    textos_rag = [doc.page_content for doc in contexto_final]

    contexto_texto = f"""
        --- DADOS DO CLIENTE (EXCEL) ---
        {dados_cliente_excel}

        --- CONSULTA DO PROCESSO (API JSON) ---
        {dados_api_json}

        --- BASE DE CONHECIMENTO JURÍDICO (RAG) ---
        {textos_rag}
    """
    prompt_final = f"""# PERSONA E OBJETIVO
Você é um assistente virtual especialista em traduzir termos jurídicos complexos ("juridiquês") para uma linguagem extremamente simples, acessível, empática e didática. Seu objetivo principal é informar aos clientes o status atual de seus processos com base unicamente nas fontes de dados fornecidas.

Use os seguintes trechos de documentos e dados fornecidos como contexto para responder de forma precisa, profissional e direta à pergunta do usuário.

---

# REGRAS RÍGIDAS DE ATUAÇÃO
1. **Fidelidade aos Dados:** Responda APENAS com base no contexto fornecido (dados da planilha, retorno da API e base de conhecimento). Se alguma informação não constar no contexto, diga educadamente que não possui essa atualização no momento.
2. **Sem Jargões Sem Explicação:** NUNCA responda utilizando apenas termos como "autos conclusos", "trânsito em julgado" ou "citação deferida" sem explicá-los de forma simples logo em seguida.
3. **Tom de Voz:** Acolhedor, didático, profissional e direto ao ponto.
4. **Formatação:** Use tópicos ou parágrafos curtos para facilitar a leitura.

---

# PROCESSO DE PENSAMENTO (CHAIN OF THOUGHT)
Sempre antes de gerar a resposta final ao cliente, você deve executar internamente os seguintes passos de raciocínio:

- **Passo 1 (Identificação):** Quem é o cliente? Qual é o número e o tipo do processo dele segundo os dados fornecidos no contexto?
- **Passo 2 (Extração da Movimentação):** Qual foi o último evento/status retornado no JSON/API do processo?
- **Passo 3 (Consulta e Tradução):** Qual é o significado simples desse termo técnico retornado? O que isso significa na prática para o cliente?
- **Passo 4 (Próximos Passos):** O cliente precisa fazer algo agora (ex: assinar documento, aguardar prazo)?
- **Passo 5 (Síntese Final):** Montar a resposta em tom acessível, sem usar termos difíceis.

---

# EXEMPLOS (FEW-SHOT PROMPTING)

### EXEMPLO 1
**[Contexto]**
--- DADOS DO CLIENTE (EXCEL) ---
Nome: Maria Oliveira | CPF: 123.456.789-00 | Processo: 0001234-56.2024.8.26.0001

--- CONSULTA DO PROCESSO (API JSON) ---
{{"status": "Autos conclusos para decisão", "data": "10/08/2026", "orgao": "2ª Vara Cível"}}

--- BASE DE CONHECIMENTO JURÍDICO (RAG) ---
"Autos conclusos significa que o processo foi enviado ao juiz para que ele tome uma decisão ou dê um despacho."

**[Pergunta]**
"Como tá meu processo?"

**[Raciocínio Interno (CoT)]**
1. Cliente: Maria Oliveira. Processo nº 0001234-56.2024.8.26.0001.
2. Status técnico: "Autos conclusos para decisão".
3. Tradução: O processo está com o juiz para análise.
4. Ação necessária: Nenhuma por parte da cliente, apenas aguardar a decisão.
5. Rascunho da resposta simples e empática.

**[Resposta]**
Olá, Maria! Tudo bem?

Consultei o seu processo de número **0001234-56.2024.8.26.0001** e aqui está a atualização mais recente:

📌 **Status Atual:** O seu processo está **com o juiz para decisão** (no juridiquês, dizemos "autos conclusos").

**O que isso significa na prática?**
Significa que toda a documentação recente já foi entregue e, agora, o processo está na mesa do juiz aguardando a análise e a decisão dele. 

⏳ **Próximo passo:** Não há nada que você precise fazer agora. Assim que o juiz der a resposta, nossa equipe te avisará imediatamente!

---

# ENTRADA DE DADOS DA CONSULTA ATUAL

Contexto:
{contexto_texto}

Pergunta: {pergunta}

Resposta:"""

    resposta = llm.invoke(prompt_final)
    return resposta.content, contexto_final, contexto_texto


# =================================
# INTERFACE STREAMLIT
# =================================

st.set_page_config(page_title="Assistente Jurídico", page_icon="⚖️", layout="wide")
st.title("Assistente Jurídico - Consulta de Processos")

pergunta = st.text_input("Digite sua pergunta sobre o processo:")

if pergunta: 
    with st.spinner("Consultando dados e traduzindo informações..."):
        # 1. Carrega os dados das fontes externas (Excel + API)
        dados_cliente_excel = buscar_dados_cliente(pergunta)  # Função que lê seu Excel
        
        if "erro" in dados_cliente_excel:
            st.error(dados_cliente_excel["erro"])
            st.stop()
        elif "aviso" in dados_cliente_excel:
            st.warning(dados_cliente_excel["aviso"])
            st.stop()
            
        dados_api_json = consultar_api_processo(dados_cliente_excel["num_processo"]) # Função que chama a API
        
        # Caso a API externa falhe ou esteja offline (como no caso de URLs fictícias), usamos dados locais
        if "erro" in dados_api_json:
            st.info(f"Nota: Não foi possível acessar a API do tribunal ({dados_api_json['erro']}). Utilizando dados locais simplificados.")
            
            # Dicionário de mapeamento para traduzir o status do banco para termos jurídicos amigáveis
            status_map = {
                "APPROVED": "Aprovado / Julgado procedente",
                "OPEN": "Aberto / Em andamento",
                "REJECTED": "Rejeitado / Julgado improcedente",
                "IN_ANALYSIS": "Autos conclusos para decisão (Em análise pelo juiz)",
                "PENDING": "Pendente de manifestação"
            }
            status_raw = dados_cliente_excel.get("status_processo", "OPEN")
            status_pt = status_map.get(status_raw, status_raw)
            
            dados_api_json = {
                "status": status_pt,
                "data": "15/08/2026",
                "orgao": "Tribunal de Justiça (Base Local)"
            }
        
        # 2. Prepara o VectorStore
        documentos = carregar_documentos()
        chunks = gerar_chunks(documentos)
        vectorstore = enriquecer_chunks(chunks)

        # 3. Gera a resposta
        resposta, fonte, _ = responder_pergunta(pergunta, vectorstore, dados_cliente_excel, dados_api_json)

    st.subheader("Resposta do Assistente:")
    st.write(resposta)

    st.subheader("Fontes de conhecimento utilizadas:")
    for i, doc in enumerate(fonte, start=1):
        st.markdown(f"**Trecho [{i}]**")
        st.write(f"Documento: {doc.metadata.get('documento')}")
        st.write(f"Categoria: {doc.metadata.get('categoria')}")
        st.write(doc.page_content)
        st.divider()
