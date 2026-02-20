import json
import re
from datetime import datetime

def to_full_iso(date_str):
    if not date_str or not isinstance(date_str, str): return date_str
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            return dt.strftime("%Y-%m-%dT00:00:00.000Z")
        except: return date_str
    return date_str

def add_months(sourcedate, months):
    import calendar
    month = sourcedate.month - 1 + months
    year = sourcedate.year + month // 12
    month = month % 12 + 1
    day = min(sourcedate.day, calendar.monthrange(year, month)[1])
    return datetime(year, month, day)

def apply_de_para_snd(data):
    """Motor de padronização De-Para"""
    serie_raw = str(data.get("serie", "")).upper()
    if "1" in serie_raw or "PRIMEIRA" in serie_raw: data["serie"] = "001"
    elif "2" in serie_raw or "SEGUNDA" in serie_raw: data["serie"] = "002"
    elif "3" in serie_raw or "TERCEIRA" in serie_raw: data["serie"] = "003"
    elif "4" in serie_raw or "QUARTA" in serie_raw: data["serie"] = "004"
    elif "ÚNICA" in serie_raw or "UNICA" in serie_raw or "UNI" in serie_raw: data["serie"] = "UNI"

    cvm_raw = str(data.get("cvm_type", "")).upper()
    if "RESTRITO" in cvm_raw or "476" in cvm_raw: data["cvm_type"] = "DISPENSA ICVM 476/09"
    elif "400" in cvm_raw: data["cvm_type"] = "ICVM 400"

    class_raw = str(data.get("class", "")).upper()
    if "SÊNIOR" in class_raw or "SENIOR" in class_raw: data["class"] = "Sênior"
    elif "SUBORDINADA" in class_raw: data["class"] = "Subordinada"
    elif "MEZANINO" in class_raw: data["class"] = "Mezanino"
    elif "NÃO CONVERSÍVEIS" in class_raw or "NAO CONVERSIVEIS" in class_raw or "SIMPLES" in class_raw:
        data["class"] = "Simples"

    col_raw = str(data.get("collateral", "")).upper()
    if "QUIROGRAFÁRIA" in col_raw or "QUIROGRAFARIA" in col_raw: data["collateral"] = "Quirografária"
    elif "REAL" in col_raw: data["collateral"] = "Real"

    idx_raw = str(data.get("index", "")).upper()
    if "PRE" in idx_raw or "PRÉ" in idx_raw:
        data["index"] = "PRÉ"
        data["index_multiplier"] = 100.0

    return data


def generate_agenda_value(data, v_meta):
    header = ["EVENT_DATE", "ACTUAL_EVENT_DATE", "EVENT", "PERCENTUAL_RATE", "STATUS", "AMOUNT", "INTERNAL_USE", "CALCULUS_REFERENCE_DATE", "PERCENTAGE_TO_PRINCIPAL_INCORPORATION"]
    rows = []
    
    intr_data = data.get("interest_rules", [])
    if isinstance(intr_data, dict):
        intr_data = [intr_data] # Aceita tanto objeto único quanto lista
        
    mat_date_str = data.get("maturity_date")
    issue_date_str = data.get("issue_date")
    
    # Motor de Juros Híbridos (Múltiplas Regras)
    for rule in intr_data:
        start_str = rule.get("start_date") or rule.get("grace")
        end_str = rule.get("end_date") or mat_date_str
        freq = rule.get("every", 6)
        if not freq or freq < 1: freq = 6 
        
        event_type = rule.get("event", "INTEREST_PAYMENT")
        
        if not start_str and issue_date_str and rule.get("every"):
            try:
                issue_dt = datetime.strptime(issue_date_str, "%Y-%m-%d")
                start_str = add_months(issue_dt, freq).strftime("%Y-%m-%d")
            except: pass

        rate_val = rule.get("rate")
        rate_fmt = str(rate_val).replace(".", ",") if rate_val is not None else ""
        
        if start_str and end_str:
            try:
                curr = datetime.strptime(start_str, "%Y-%m-%d")
                end = datetime.strptime(end_str, "%Y-%m-%d")
                
                safe_counter = 0
                while curr <= end and safe_counter < 500:
                    d_str = curr.strftime("%d/%m/%Y")
                    rows.append([d_str, d_str, event_type, rate_fmt, "", "", False, "", ""])
                    curr = add_months(curr, freq)
                    safe_counter += 1
            except Exception:
                pass

    # Amortização
    amort_engine = data.get("amortization_engine") or {}
    for item in amort_engine.get("schedule", []):
        try:
            d_br = datetime.strptime(item["date"], "%Y-%m-%d").strftime("%d/%m/%Y")
            rows.append([d_br, d_br, "AMORTIZATION", str(item["percentage"]).replace(".", ","), "", "", False, "", ""])
        except: continue

    # Resgate
    if mat_date_str:
        try:
            m_br = datetime.strptime(mat_date_str, "%Y-%m-%d").strftime("%d/%m/%Y")
            rows.append([m_br, m_br, "MATURITY_REDEMPTION", "", "", "-", False, "", ""])
        except: pass

    rows.sort(key=lambda x: datetime.strptime(x[0], "%d/%m/%Y"))
    
    unique_rows = []
    seen = set()
    for row in rows:
        key = (row[0], row[2])
        if key not in seen:
            unique_rows.append(row)
            seen.add(key)
            
    return [header] + unique_rows


def format_v11_1(data, template_data=None):
    if isinstance(data, list): data = data[0]

    data = apply_de_para_snd(data)
    
    # Extrai o nó raiz para juros (pega a primeira regra como raiz, o motor faz o resto)
    intr_data = data.get("interest_rules", [])
    if isinstance(intr_data, list) and len(intr_data) > 0:
        intr = intr_data[0]
    elif isinstance(intr_data, dict):
        intr = intr_data
    else:
        intr = {}
        
    amort = data.get("amortization_engine") or {}
    
    if not intr.get("grace") and data.get("issue_date") and intr.get("every"):
        try:
            issue_dt = datetime.strptime(data["issue_date"], "%Y-%m-%d")
            intr["grace"] = add_months(issue_dt, int(intr["every"])).strftime("%Y-%m-%d")
        except: pass

    amort_grace = None
    amort_every = None
    schedule = amort.get("schedule", [])
    has_amort_schedule = bool(schedule)
    
    if has_amort_schedule:
        try:
            schedule_sorted = sorted(schedule, key=lambda x: x["date"])
            amort_grace = schedule_sorted[0]["date"]
            if len(schedule_sorted) > 1:
                d1 = datetime.strptime(schedule_sorted[0]["date"], "%Y-%m-%d")
                d2 = datetime.strptime(schedule_sorted[1]["date"], "%Y-%m-%d")
                amort_every = (d2.year - d1.year) * 12 + d2.month - d1.month
        except Exception:
            pass

    idx = data.get("index", "")
    if idx in ["DI", "PRE", "PRÉ"]:
        final_term = 252
    else:
        final_term = intr.get("term") 

    debtor_cnpj = data.get("debtor_cnpj")
    if debtor_cnpj:
        debtor_cnpj = debtor_cnpj.replace(".", "").replace("/", "").replace("-", "")

    final_obj = {
        "B3 Code": data.get("ticker"),
        "Amortization - Every": amort_every if amort_every else None,
        "Amortization - Grace": to_full_iso(amort_grace) if amort_grace else None,
        "Amortization - Rate": None,
        "Amortization - Unit": "MES" if has_amort_schedule else None,
        "Amortization Type": "Parcelado" if has_amort_schedule else "-",
        "Article 14": "", 
        "Article 24": "",
        "CNPJ": data.get("cnpj", "").replace(".", "").replace("/", "").replace("-", "") if data.get("cnpj") else None,
        "CVM Register Date": to_full_iso(data.get("cvm_date")),
        "CVM Register Type": data.get("cvm_type"),
        "Calculation Criteria": data.get("calc_criteria", "Padrão - SND"),
        "Class": data.get("class"),
        "Collateral": data.get("collateral"),
        "Company": data.get("company"),
        "Concentration": None,
        "Correct Every": None,
        "Currency Unit 1": "R$",
        "Currency Unit 2": "R$",
        "Current Nominal Value": data.get("current_nominal"),
        "Current Nominal Value Reference Date": to_full_iso(data.get("ref_date", data.get("issue_date"))),
        "Debtor": data.get("debtor"),                 
        "Debtor CNPJ": debtor_cnpj,                   
        "Depositary Institution": data.get("depositary"),
        "Distribution Start Date": to_full_iso(data.get("dist_start", data.get("issue_date"))),
        "Early Redemption (call option)": data.get("redemption", {}).get("call_option", "N") if data.get("redemption") else "N",
        "Early Redemption - Grace": None,
        "Early Redemption - Premium 1": None,
        "Early Redemption - Premium 2": None,
        "Early Redemption - Type 1": None,
        "Early Redemption - Type 2": None,
        "Events Agenda Anbima": [],
        "Exit Date": to_full_iso(data.get("exit_date", data.get("maturity_date"))),
        "Exit Reason": None,
        "Extraordinary Amortization - Grace": None,
        "ISIN": data.get("isin", ""),
        "Index": data.get("index"),
        "Index Criteria": "-",
        "Index Multiplier": data.get("index_multiplier", 1.0),
        "Interest New Criteria- Criteria": intr.get("criteria", "Útil"),
        "Interest New Criteria- Every": intr.get("every"),
        "Interest New Criteria- Grace": to_full_iso(intr.get("grace")),
        "Interest New Criteria- Rate": intr.get("rate"),
        "Interest New Criteria- Term": final_term,
        "Interest New Criteria- Type": intr.get("type", "Exponencial"),
        "Interest New Criteria- Unit": intr.get("unit", "MES"),
        "Issue": data.get("issue"),
        "Issue Date": to_full_iso(data.get("issue_date")),
        "Lead Underwriter": data.get("lead_underwriter", ""),
        "Mandatory Bank": data.get("mandatory_bank", ""),
        "Maturity Date": to_full_iso(data.get("maturity_date")),
        "Nominal Value": data.get("nominal_value"),
        "Not SND Swapped Quantity": 0,
        "Participation - Description": None,
        "Participation - Every": None,
        "Participation - Grace": None,
        "Participation - Rate": 0,
        "Participation - Unit": "-",
        "Price Index Reference Day": data.get("index_ref_day"),
        "Quantity Canceled": None,
        "Quantity Issued": data.get("qty_issued"),
        "Quantity Redeemed": 0,
        "Quantity in Market": data.get("qty_market", data.get("qty_issued")),
        "Quantity in Treasury": 0,
        "Repactuation Date": None,
        "SND Converted Quantity": None,
        "SND Swapped Quantity": None,
        "Serie": data.get("serie"),
        "Standard Deed": None,
        "Status": data.get("status", "Ativo"),
        "Tax Free (Law 12_431)": data.get("tax_free", "N"), 
        "Tax Free Debenture (Law 12_431)": data.get("tax_free", "N"), 
        "Trustee": data.get("trustee"),
        "Type": None,
        "Yield Start Date": to_full_iso(data.get("yield_start", data.get("issue_date"))),
        "calculation_method": "REGULAR",
        "custom_debenture": False,
        "has_agenda": True,
        "has_price": True,
        "instrumentType": data.get("instrument_type"), 
        "is_callable": False,
        "is_callable_checked": True,
        "is_multiplicative_amortization": True,
        "is_validated": True,
        "redeemed_date": to_full_iso(data.get("maturity_date")),
        "register_checked": True,
        "were_redeemed": False,
        "sector": "UNDEFINED",
        "fi_analytics_agenda": {}
    }

    agendas = []
    v_list = data.get("versions_metadata") or [{"id": 1, "event": "Original"}]
    for v in v_list:
        agenda_obj = {
            "version": v["id"],
            "initial_date": {"$date": to_full_iso(data.get("issue_date")).replace(".000Z", "Z")},
            "final_date": None,
            "value": generate_agenda_value(data, v)
        }
        agendas.append(agenda_obj)
    
    final_obj["fi_analytics_agenda"] = {"agenda": agendas}

    if template_data:
        tpl_ref = template_data[0] if isinstance(template_data, list) else template_data
        final_obj = match_structure(final_obj, tpl_ref)

    return json.dumps([final_obj], indent=2, ensure_ascii=False)


def match_structure(target, reference):
    if not isinstance(target, dict) or not isinstance(reference, dict):
        return target
    ordered = {}
    for key in reference.keys():
        if key in target:
            if isinstance(target[key], dict) and isinstance(reference[key], dict):
                ordered[key] = match_structure(target[key], reference[key])
            else:
                ordered[key] = target[key]
        else:
            ordered[key] = None
    for key in target.keys():
        if key not in ordered:
            ordered[key] = target[key]
    return ordered

def process_json_data(raw_data, output_file: str, template_file: str = None) -> None:
    if isinstance(raw_data, dict):
        data_list = [raw_data]
    else:
        data_list = raw_data

    template_data = None
    if template_file:
        try:
            with open(template_file, 'r', encoding='utf-8') as f:
                template_data = json.load(f)
        except: pass

    final_output_list = []
    for item in data_list:
        processed_str = format_v11_1(item, template_data)
        processed_obj = json.loads(processed_str)[0] 
        final_output_list.append(processed_obj)

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(final_output_list, f, indent=2, ensure_ascii=False)

def process_json_file(input_file: str, output_file: str, template_file: str = None) -> None:
    with open(input_file, 'r', encoding='utf-8') as f:
        raw_data = json.load(f)
    process_json_data(raw_data, output_file, template_file)