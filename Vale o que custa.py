import math
import io
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Vale o que custa?", layout="centered")

st.title("Vale o que custa? – Simulador de Gráfica")
st.caption("Preencha todos os campos. O tipo é apenas para categorização/analytics.")

# --- Upload da base ---
base_file = st.file_uploader("Carregue a planilha base (.xlsx)", type=["xlsx"])
if not base_file:
    st.info("Carregue a planilha **vale-o-que-custa-base-FINAL.xlsx** para começar.")
    st.stop()

xls = pd.ExcelFile(base_file)
df_imp = xls.parse("impressao")
df_acab = xls.parse("acabamentos")

# Catálogos auxiliares (opcional)
papeis = sorted(df_imp["tipo_papel"].astype(str).unique())
formatos = sorted(df_imp["formato"].astype(str).unique())
cores = ["PB","Color"]
versos = ["1x0","1x1"]

st.subheader("Pedido")
colA, colB = st.columns(2)
with colA:
    cidade = st.text_input("Cidade", "")
    tipo_pedido = st.selectbox("Tipo (apenas categorização)", [
        "Avaliacao","Cartao Resposta","Material Didatico","Carta Dourada",
        "Certificado Olimpico","Certificado A+","Apostila","Outros"
    ])
with colB:
    unidade = st.text_input("Unidade", "")

col1, col2 = st.columns(2)
with col1:
    tipo_papel = st.selectbox("Tipo de papel", papeis)
    formato = st.selectbox("Formato", formatos)
    cor = st.selectbox("Cor", cores)
with col2:
    verso = st.selectbox("Impressão (1x0=frente, 1x1=frente e verso)", versos)
    paginas_pdf = st.number_input("Páginas do arquivo (inteiro ≥1)", min_value=1, step=1, value=1)
    tiragem = st.number_input("Tiragem (cópias ≥1)", min_value=1, step=1, value=1)

st.markdown("### Itens (Arquivos/Cópias)")
st.caption("Liste cada arquivo com a sua quantidade de cópias e páginas.")
itens = []
with st.form("itens_form"):
    qtd_itens = st.number_input("Quantos itens você quer listar?", min_value=1, step=1, value=1)
    for i in range(qtd_itens):
        st.markdown(f"**Item {i+1}**")
        desc = st.text_input(f"Descrição {i+1}", key=f"desc_{i}")
        cop = st.number_input(f"Cópias {i+1}", min_value=1, step=1, value=tiragem, key=f"cop_{i}")
        pags = st.number_input(f"Páginas {i+1}", min_value=1, step=1, value=paginas_pdf, key=f"pags_{i}")
        itens.append({"descricao": desc, "copias": int(cop), "paginas": int(pags)})
    observacoes = st.text_area("Observações (opcional)", "")
    outros_detalhe = st.text_input("Detalhe (obrigatório se Tipo=Outros)", "")
    submitted = st.form_submit_button("Validar e calcular")

if not submitted:
    st.stop()

# --- Validação básica ---
errors = []
alerts = []

if tipo_pedido == "Outros" and not outros_detalhe.strip():
    errors.append("Para Tipo=Outros, preencha 'Detalhe'.")

# Buscar preço unitário
row = df_imp[
    (df_imp["tipo_papel"].astype(str)==tipo_papel) &
    (df_imp["formato"].astype(str)==formato) &
    (df_imp["cor"].astype(str)==cor) &
    (df_imp["verso"].astype(str)==verso) &
    (df_imp.get("ativo", True) != False)
]

if row.empty:
    errors.append(f"Preço não encontrado para (papel={tipo_papel}, formato={formato}, cor={cor}, verso={verso}). "
                  "Cadastre na aba 'impressao'.")

if verso=="1x1" and (paginas_pdf % 2 == 1):
    alerts.append("Verso 1x1 com número de páginas ímpar; considere inserir página em branco.")

# Acabamentos escolhidos via multiselect dinâmico
st.markdown("### Acabamentos")
acab_catalogo = df_acab[df_acab.get("ativo", True) != False]["acabamento"].astype(str).tolist()
selecionados = st.multiselect("Selecione acabamentos", acab_catalogo, default=[])
acabamentos = []
for nome in selecionados:
    linha = df_acab[df_acab["acabamento"].astype(str)==nome].iloc[0]
    base = str(linha["base"])
    preco_unit = float(linha["preco_unit"])
    # quantidade calculada depois
    acabamentos.append({"nome": nome, "base": base, "preco_unit": preco_unit})

if errors:
    st.error("Erros de validação:")
    for e in errors:
        st.write("- ", e)
    st.stop()

# --- Cálculo ---
preco_unit = float(row.iloc[0]["preco_unit"])
paginas_cobradas = paginas_pdf  # preço já contempla 1x0/1x1
custo_impressao = round(paginas_cobradas * tiragem * preco_unit, 2)

acab_rows = []
for a in acabamentos:
    if a["base"] == "por_copia":
        qtd = tiragem
    elif a["base"] == "por_pagina":
        qtd = paginas_pdf * tiragem
    elif a["base"] == "por_folha":
        folhas = math.ceil(paginas_pdf/2) if verso=="1x1" else paginas_pdf
        qtd = folhas * tiragem
    else:  # por_trabalho
        qtd = 1
    subtotal = round(qtd * a["preco_unit"], 2)
    acab_rows.append({**a, "quantidade": qtd, "subtotal": subtotal})

setup = 0.0
descontos = 0.0
# (se quiser, leia params de uma aba 'parametros' aqui)

subtotal = round(custo_impressao + sum(r["subtotal"] for r in acab_rows) + setup - descontos, 2)
total = subtotal

# --- Quadro copiável (Markdown) ---
acab_legenda = ", ".join([r["nome"] for r in acab_rows]) if acab_rows else "Sem"
imp_legivel = "Frente e Verso (1x1)" if verso=="1x1" else "Frente (1x0)"
quadro_md = (
    f"| **CIDADE** | {cidade or '-'} | **UNIDADE** | {unidade or '-'} |\n"
    f"|---|---|---|---|\n"
    f"| **PAPEL** | {tipo_papel} {formato} | **COR** | {cor} |\n"
    f"| **IMPRESSÃO** | {imp_legivel} | **ACABAMENTO** | {acab_legenda} |\n\n"
    f"**ARQUIVOS/CÓPIAS**\n"
)
for it in itens:
    linha = f"- {it['descricao']} – {it['copias']} cópias – {it['paginas']} páginas"
    quadro_md += linha + "\n"

st.markdown("### Resultado")
if alerts:
    st.warning("Avisos:")
    for a in alerts:
        st.write("- ", a)

st.markdown("**Custo estimado**")
st.write(f"- Impressão: R$ {custo_impressao:,.2f}".replace(",", "X").replace(".", ",").replace("X","."))  # formata PT-BR
for r in acab_rows:
    st.write(f"- {r['nome']}: R$ {r['subtotal']:,.2f}".replace(",", "X").replace(".", ",").replace("X","."))
st.write(f"- Total: R$ {total:,.2f}".replace(",", "X").replace(".", ",").replace("X","."))

st.markdown("---")
st.markdown("**Quadro copiável**")
st.code(quadro_md, language="markdown")
st.info("Caso esteja de acordo, copie o quadro acima e envie por email solicitando esta impressão.")
