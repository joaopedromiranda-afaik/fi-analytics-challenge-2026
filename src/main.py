import argparse
import json
import logging
import os
import re
from typing import Any, Dict

from dotenv import load_dotenv # type: ignore
from gemini_client import GeminiClient
from parser import parse_model_output
from pdf_reader import read_pdf_text
from prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
# Importando a nova função que processa direto da memória
from import_json import process_json_data 

def build_client() -> GeminiClient:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is required.")
    
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    temperature = float(os.getenv("GEMINI_TEMPERATURE", "0.1"))
    max_tokens = int(os.getenv("GEMINI_MAX_TOKENS", "8000"))
    
    return GeminiClient(
        api_key=api_key,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
    )

def run_extraction(document_text: str, file_name: str) -> Dict[str, Any]:
    client = build_client()
    
    # Limpa o nome do ficheiro para obter o Ticker
    clean_ticker = get_clean_ticker(file_name)
    
    user_prompt = USER_PROMPT_TEMPLATE.format(
        document_text=document_text,
        file_name=clean_ticker,
    )
    raw = client.chat_completion(SYSTEM_PROMPT, user_prompt)
    data = parse_model_output(raw)
    
    # --- INJEÇÃO FORÇADA (O Pulo do Gato) ---
    # Garante que o Ticker vai estar no ficheiro final, independentemente do que a IA faça
    if data and isinstance(data, list) and len(data) > 0:
        data[0]["ticker"] = clean_ticker
        
    return data

def maybe_truncate_text(text: str) -> str:
    max_chars = int(os.getenv("MAX_DOC_CHARS", "60000"))
    if len(text) <= max_chars:
        return text
    
    head_chars = int(os.getenv("DOC_HEAD_CHARS", "30000"))
    tail_chars = int(os.getenv("DOC_TAIL_CHARS", "30000"))
    if head_chars + tail_chars > max_chars:
        head_chars = max_chars // 2
        tail_chars = max_chars - head_chars
        
    logging.warning(
        "Document text too large (%s chars). Truncating to %s chars (head %s + tail %s).",
        len(text),
        head_chars + tail_chars,
        head_chars,
        tail_chars,
    )
    
    return (
        text[:head_chars]
        + "\n\n[TRUNCATED]\n\n"
        + text[-tail_chars:]
    )

def load_text_from_args(args: argparse.Namespace) -> tuple[str, str]:
    if args.text:
        with open(args.text, "r", encoding="utf-8") as handle:
            return handle.read(), os.path.basename(args.text)
    if args.pdf:
        return read_pdf_text(args.pdf), os.path.basename(args.pdf)
    raise ValueError("Provide --pdf or --text.")

def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    load_dotenv(override=True)
    
    parser = argparse.ArgumentParser(description="Extract debenture/CRA/CRI data from PDF using Google Gemini LLM.")
    parser.add_argument("--pdf", type=str, help="Path to PDF file")
    parser.add_argument("--text", type=str, help="Path to TXT file")
    # Agora temos apenas um output principal, que será o Gabarito limpo
    parser.add_argument("--out", type=str, default=None, help="Path to output final JSON (default: .saida/{input_filename}.json)")
    
    args = parser.parse_args()
    
    document_text, file_name = load_text_from_args(args)
    logging.info("Document text loaded: %s chars", len(document_text))
    
    document_text = maybe_truncate_text(document_text)
    
    # Gerar nome de saída baseado no arquivo de entrada se não for especificado
    input_base_name = os.path.splitext(file_name)[0]
    if args.out is None:
        args.out = f".saida/{input_base_name}.json"
        
    # Criar pasta .saida/ se não existir
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    
    # Extrai os dados (fica apenas na memória RAM)
    raw_data = run_extraction(document_text, file_name)
    
    # Processa os dados da memória e salva o arquivo final
    logging.info("Processing JSON directly to gabarito format in memory...")
    process_json_data(raw_data, args.out)
    
    logging.info("Gabarito final saved to %s", args.out)

if __name__ == "__main__":
    main()