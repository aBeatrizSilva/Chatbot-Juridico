import os
import re
import pandas as pd
import requests

# Caminhos para os arquivos Excel de clientes e processos
EXCEL_PATH = "documentos/cliente-juridico.xlsx"
PROCESSO_PATH = "documentos/processo-juridico.xlsx"

def buscar_dados_cliente(pergunta: str) -> dict:
    """
    Busca os dados do cliente na planilha Excel.
    Une os dados de cliente e processo para retornar informações completas.
    Tenta encontrar por Nome (busca textual) ou por CPF/Número de processo extraído do texto.
    """
    if not os.path.exists(EXCEL_PATH):
        return {"erro": f"Planilha de clientes não encontrada em '{EXCEL_PATH}'."}
    if not os.path.exists(PROCESSO_PATH):
        return {"erro": f"Planilha de processos não encontrada em '{PROCESSO_PATH}'."}

    try:
        # Lê as planilhas Excel
        df_clientes = pd.read_excel(EXCEL_PATH)
        df_processos = pd.read_excel(PROCESSO_PATH)

        # Garante que as chaves de junção tenham o mesmo tipo (int)
        df_clientes['ID'] = df_clientes['ID'].astype(int)
        df_processos['client_id'] = df_processos['client_id'].astype(int)

        # Une as tabelas de clientes e processos usando as chaves corretas
        df = pd.merge(df_clientes, df_processos, left_on='ID', right_on='client_id', how='inner')

        # Garante que as colunas sejam tratadas como strings
        df['name'] = df['name'].astype(str)
        df['cpf_or_cnpj'] = df['cpf_or_cnpj'].astype(str)
        df['number'] = df['number'].astype(str)

        # 1. Tenta buscar por correspondência no Nome do cliente
        resultado = df[df['name'].str.contains(pergunta, case=False, na=False)]

        # 2. Se não achou pelo nome, tenta encontrar sequências de dígitos (CPF ou Número de Processo)
        if resultado.empty:
            digitos = re.sub(r'\D', '', pergunta)
            if digitos:
                resultado = df[
                    df['cpf_or_cnpj'].str.replace(r'\D', '', regex=True).str.contains(digitos) |
                    df['number'].str.replace(r'\D', '', regex=True).str.contains(digitos)
                ]

        # Se encontrou algum registro, retorna o primeiro como dicionário
        if not resultado.empty:
            cliente = resultado.iloc[0].to_dict()
            return {
                "nome": str(cliente.get("name", "")),
                "cpf": str(cliente.get("cpf_or_cnpj", "")),
                "num_processo": str(cliente.get("number", "")),
                "status_processo": str(cliente.get("status", ""))
            }

        # Retorno padrão se não encontrar o cliente
        return {"aviso": "Nenhum cliente ou processo correspondente foi localizado na base de dados."}

    except Exception as e:
        return {"erro": f"Falha ao ler dados das planilhas: {str(e)}"}


def consultar_api_processo(num_processo: str) -> dict:
    """
    Realiza uma requisição HTTP tradicional para a API REST externa do tribunal/Datajud.
    Retorna dicionário de erro se a requisição falhar, permitindo fallback local.
    """
    if not num_processo or not isinstance(num_processo, str):
        return {"erro": "Número de processo inválido ou ausente."}

    # URL mockada/fictícia da API do tribunal
    api_url = f"https://api.tribunal.gov.br/v1/processos/{num_processo}"
    headers = {
        "Content-Type": "application/json"
    }

    try:
        # Chamada HTTP GET determinística com timeout curto
        response = requests.get(api_url, headers=headers, timeout=3)

        # Se a API retornar sucesso (status 200)
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return {"erro": f"Processo {num_processo} não foi encontrado na base do tribunal."}
        else:
            return {"erro": f"Erro na API do tribunal. Código HTTP {response.status_code}"}

    except requests.exceptions.RequestException as e:
        # Trata falhas de conexão, timeout, etc.
        return {"erro": "API externa offline ou inacessível"}