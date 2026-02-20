# Debenture PDF Extractor (Google Gemini + Python)

Projeto para extrair informacoes de PDFs de debentures brasileiras usando a API do Google Gemini. O LLM identifica os campos e o Python formata e gera JSON.

## Requisitos

- Python 3.10+
- Chave da API do Google Gemini (obtenha em https://aistudio.google.com/app/apikey)
- **Tesseract OCR** (dependência de sistema)
  - Windows: Instale via `choco install tesseract` ou baixe em https://github.com/UB-Mannheim/tesseract/wiki
  - Linux: `sudo apt-get install tesseract-ocr`
  - macOS: `brew install tesseract`

## Instalacao

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuracao

Crie o arquivo `.env` e preencha as variaveis:

```
GEMINI_API_KEY=suachave
GEMINI_MODEL=gemini-2.5-flash
GEMINI_TEMPERATURE=0.1
GEMINI_MAX_TOKENS=8000
```

## Uso

```bash
python src/main.py --pdf ./.entrada/debenture.pdf --out ./.saida/saida.json
```

Se quiser apenas enviar texto (sem PDF), use:

```bash
python src/main.py --text ./.entrada/debenture.txt --out ./.saida/saida.json
```

## Saida

O JSON contem campos comuns de debentures (emissao, emissor, serie, taxa, indexador, valores, datas, garantias, etc.).

## Observacoes

- O modelo retorna JSON estrito. Se vier texto extra, o parser tenta recuperar o bloco JSON.
- Ajuste o prompt em `src/prompts.py` se precisar de novos campos.
