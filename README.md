# ⚖️ Chatbot Jurídico - Consulta de Processos e RAG

Este é um assistente virtual inteligente desenvolvido com **Streamlit**, **LangChain** e **OpenAI**. O objetivo principal do projeto é traduzir termos jurídicos complexos (o "juridiquês") para uma linguagem simples, acolhedora e didática, permitindo que clientes acompanhem o andamento de seus processos judiciais com dificuldade.

O sistema integra dados cadastrais de clientes com informações de processos armazenados em planilhas locais (Excel), simula consultas a uma API externa de tribunal e utiliza um banco de dados vetorial (**Chroma**) para buscar termos em um glossário jurídico em formato PDF (**RAG**).

---

## 🚀 Funcionalidades

1. **Busca Híbrida de Clientes (Excel)**:
   * Permite consultar o cliente na planilha local (`documentos/cliente-juridico.xlsx`) a partir do nome ou extraindo automaticamente sequências de dígitos correspondentes ao CPF ou ao número do processo.
2. **Cruzamento de Dados Processuais**:
   * Associa automaticamente o cadastro do cliente ao processo correspondente localizado no banco local (`documentos/processo-juridico.xlsx`).
3. **Resiliência e Fallback da API**:
   * Realiza requisições HTTP determinísticas para simular a busca na API externa do tribunal. Caso a API esteja offline ou ocorra falha de conexão, o sistema faz o fallback automático e recupera o status do processo na base local.
4. **Base de Conhecimento Jurídico (RAG - Retrieval-Augmented Generation)**:
   * Lê glossários e manuais jurídicos em PDF (`documentos/glossario-juridico.pdf`) para responder de forma precisa e contextualizada às dúvidas técnicas do cliente.
5. **Reranking Semântico**:
   * Reordena os trechos de conhecimento jurídico recuperados utilizando um modelo de linguagem para garantir que as fontes mostradas sejam extremamente relevantes para a pergunta do usuário.
6. **Interface Interativa Web**:
   * Frontend limpo e dinâmico feito em Streamlit com suporte a spinners de carregamento, alertas visuais de aviso/erro e histórico de fontes consultadas.

---

## 📁 Estrutura do Repositório

```text
├── documentos/
│   ├── cliente-juridico.xlsx   # Planilha com dados pessoais dos clientes (Nome, CPF, etc.)
│   ├── processo-juridico.xlsx  # Planilha com dados do processo vinculado (Número, Status local)
│   └── glossario-juridico.pdf  # Base jurídica em formato PDF para o RAG
├── .env                        # Variáveis de ambiente (Chaves de API)
├── .gitignore                  # Arquivos ignorados pelo Git
├── agente.py                   # Interface do Streamlit, pipeline RAG e lógica principal do Chatbot
├── backend.py                  # Busca de planilhas locais (Pandas) e integração com a API do Tribunal
└── README.md                   # Documentação do projeto
```

---

## 🔧 Instalação e Configuração

### 1. Pré-requisitos
Certifique-se de ter o **Python 3.9** ou superior instalado em seu sistema.

### 2. Instalação das Dependências
No seu terminal, instale os pacotes necessários utilizando o pip:

```bash
pip install streamlit pandas requests openpyxl langchain langchain-openai langchain-community pypdf chromadb python-dotenv annotated-types
```

### 3. Configuração das Variáveis de Ambiente
Crie um arquivo chamado `.env` na raiz do projeto e configure a sua chave da OpenAI:

```env
OPENAI_API_KEY=sua-chave-api-da-openai-aqui
```

---

## 🎮 Como Executar

Inicie a aplicação utilizando o Streamlit:

```bash
streamlit run agente.py
```

A aplicação abrirá automaticamente no seu navegador padrão (geralmente no endereço `http://localhost:8501`).

### 📝 Exemplos de Teste
Para testar a busca de dados locais, digite perguntas que citem algum cliente cadastrado no arquivo `documentos/cliente-juridico.xlsx`, por exemplo:
* *"Como está o processo do **Cliente 1**?"*
* *"Qual é a situação do processo do CPF **218.087.276-06**?"*
* *"O que significa o último andamento do processo **PROC-2026005**?"*

O assistente buscará os dados, consultará o status do processo (com fallback amigável caso a API fictícia esteja indisponível), pesquisará no glossário PDF o significado dos termos técnicos, ordenará os resultados por relevância e gerará uma explicação didática.
