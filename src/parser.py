import json
import re
import logging

def fix_json_syntax(text):
    """Corrige erros comuns de sintaxe da IA (vírgulas sobrando ou coladas)"""
    text = re.sub(r',\s*([\]}])', r'\1', text)
    if re.search(r'}\s*{', text):
        fixed = re.sub(r'}\s*{', '}, {', text)
        return f"[{fixed}]"
    return text

def parse_model_output(raw_text: str):
    """Extrai e corrige JSON da IA, com logs pesados de debug."""
    if not raw_text:
        logging.error("A IA retornou um texto vazio.")
        return []

    cleaned_text = raw_text.strip()
    
    # Tratamento agressivo de Markdown
    if "```" in cleaned_text:
        match = re.search(r'```(?:json)?(.*?)```', cleaned_text, re.DOTALL)
        if match:
            cleaned_text = match.group(1).strip()
        else:
            # Se ela abriu ```json mas foi cortada antes de fechar
            cleaned_text = re.sub(r'^```(?:json)?', '', cleaned_text).strip()

    cleaned_text = fix_json_syntax(cleaned_text)

    # Tentativa 1: Leitura Direta
    try:
        data = json.loads(cleaned_text)
        return data if isinstance(data, list) else [data]
    except json.JSONDecodeError:
        pass

    # Tentativa 2: Caça ao JSON (Mesmo se estiver quebrado)
    match = re.search(r'(\{.*\}|\[.*\])', cleaned_text, re.DOTALL)
    if match:
        candidate = match.group(1)
        candidate = fix_json_syntax(candidate)
        try:
            data = json.loads(candidate)
            return data if isinstance(data, list) else [data]
        except json.JSONDecodeError as e:
            logging.error(f"[ERROR] A IA errou a sintaxe do JSON: {e}")
            logging.error(f"[DEBUG] Final do texto quebrado: {candidate[-400:]}")
    else:
        # Se não achou chaves, a IA provavelmente respondeu texto comum ou foi cortada
        logging.error("[ERROR] A IA NÃO gerou chaves de JSON.")
        logging.error(f"[DEBUG] Resposta completa da IA (primeiros 1000 chars):\n{raw_text[:1000]}")

    logging.error("Retornando vazio para proteger a integridade do banco de dados.")
    return []