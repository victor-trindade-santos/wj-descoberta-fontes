"""Limpa da memoria de fontes (cache_fontes.json) o estrago de uma manutencao de site (v8.10).

Na madrugada do lote v8.8 o BNE e o Trabalha Brasil ficaram em manutencao; o motor (antes da v8.10) leu isso como "sem vagas legiveis":
somou execucoes secas nas fontes aprendidas e gravou esperas. Para os hosts dados (e subdominios), este script:
  - zera `sem_vaga_seguidas` das fontes aprendidas (chaves "area|pais");
  - remove as esperas (chaves "seca|...": por filtro e estruturais).
O motor APAGA a fonte aprendida ao chegar a FONTE_SEM_VAGA_MAX execucoes secas (nao ha "desativada"): essas nao voltam pelo cache; a busca
reaprende quando o site entregar de novo, ou use --restaurar-de com os runs do lote (reconstroi a fonte a partir dos runs em que ela entregou
vaga relevante, so nas areas em que ela nao existe mais). Antes de gravar, copia o arquivo para <arquivo>.bak-AAAAmmdd-HHMMSS.

Uso:
  python limpar_cache_fontes.py --hosts bne.com.br,trabalhabrasil.com.br [--arquivo cache_fontes.json] [--dry-run]
  python limpar_cache_fontes.py --hosts bne.com.br,trabalhabrasil.com.br --restaurar-de massa-v88/runs.zip
"""
import argparse, datetime, json, os, shutil, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import descoberta as d


def casa(chave, hosts):
    h = chave.split("/")[0].lower().removeprefix("www.")
    return any(h == x or h.endswith("." + x) for x in hosts)


def ler_runs(origem):
    """Runs (dict de cada JSON) de um runs.zip ou de uma pasta runs/, em ordem de gerado_em."""
    out = []
    if os.path.isdir(origem):
        for fn in sorted(os.listdir(origem)):
            if fn.endswith(".json"): out.append(json.load(open(os.path.join(origem, fn), encoding="utf-8")))
    else:
        with zipfile.ZipFile(origem) as z:
            out = [json.loads(z.read(n)) for n in sorted(z.namelist()) if n.endswith(".json")]
    return sorted(out, key=lambda D: D.get("gerado_em") or "")


def entregas(D, hosts):
    """[(fontes_key, chave, registro)] das fontes dos hosts que entregaram vaga relevante no run (mesma regra do motor em run_niche)."""
    out = []
    for run in D.get("runs") or []:
        prof = run.get("profile") or {}
        for c in run.get("candidatos") or []:
            k = c.get("key") or ""
            if not casa(k, hosts) or not c.get("fonte_valida"): continue
            rel = [j for j in run.get("vagas") or [] if j.get("source") == k and j.get("fit_class") == "relevante"]
            if not rel: continue
            por_uf = {}
            for j in rel:
                u = d.job_uf(j)
                if u: por_uf[u] = por_uf.get(u, 0) + 1
            entrada = None
            if c.get("estrategia") == "JSON_LD":
                # listing_url do motor = pagina sondada com mais JobPosting (>= 2); o rastro guarda quantos cada pagina tinha
                best = 0
                for e in run.get("rastro") or []:
                    a = e.get("achou") if isinstance(e.get("achou"), dict) else {}
                    n = a.get("jsonld_vagas") or 0
                    if e.get("etapa") == "E5" and e.get("fonte") == k and n >= 2 and n >= best:
                        best, entrada = n, e.get("url")
            elif c.get("estrategia") == "FEED":
                entrada = c.get("result_url")
            out.append((d.fontes_key(prof), prof, k, {
                "host": c.get("host"), "estrategia": c.get("estrategia"), "ats": [c["ats"], c.get("slug")] if c.get("ats") else None,
                "entrada": entrada, "relevantes": len(rel), "compativeis": sum(1 for j in rel if j.get("local_ok") is True), "por_uf": por_uf,
                "quando": D.get("gerado_em")}))
    return out


def main():
    ap = argparse.ArgumentParser(description="Limpa seca/espera e contagem de execucoes secas de hosts na memoria de fontes")
    ap.add_argument("--hosts", required=True, help="hosts separados por virgula (casa tambem os subdominios)")
    ap.add_argument("--arquivo", default=os.path.join(HERE, "cache_fontes.json"))
    ap.add_argument("--dry-run", action="store_true", help="so mostra o que mudaria")
    ap.add_argument("--restaurar-de", default=None, help="runs.zip ou pasta runs/ de um lote: recria as fontes apagadas que entregaram nele")
    a = ap.parse_args()
    hosts = [h.strip().lower().removeprefix("www.") for h in a.hosts.split(",") if h.strip()]
    if not os.path.exists(a.arquivo): sys.exit(f"sem {a.arquivo}")
    mem = json.load(open(a.arquivo, encoding="utf-8"))
    mud = []
    for kk in list(mem):
        fontes = (mem[kk] or {}).get("fontes") or {}
        if kk.startswith("seca|"):
            for k in [k for k in fontes if casa(k, hosts)]:
                v = fontes.pop(k)
                mud.append(f"espera removida   {kk} :: {k} (motivo {v.get('motivo')}, falhas {v.get('falhas')}, ate {v.get('ate')})")
            if not fontes: del mem[kk]
        else:
            for k, v in fontes.items():
                if casa(k, hosts) or casa(v.get("host") or "", hosts):
                    if v.get("sem_vaga_seguidas", 0):
                        mud.append(f"secas zeradas     {kk} :: {k} (sem_vaga_seguidas {v['sem_vaga_seguidas']} -> 0"
                                   f"{', estava desativada' if v['sem_vaga_seguidas'] >= d.FONTE_SEM_VAGA_MAX else ''})")
                        v["sem_vaga_seguidas"] = 0
    puladas = []
    if a.restaurar_de:
        novas = {}
        for D in ler_runs(a.restaurar_de):
            for fk, prof, k, r in entregas(D, hosts):
                fontes = (mem.get(fk) or {}).get("fontes") or {}
                if k in fontes and (fk, k) not in novas: continue  # ainda existe no cache: o registro atual vale mais que o do lote
                n = novas.setdefault((fk, k), {"area": prof.get("area"), "pais": d.profile_country(prof)[0], "reg": {
                    "host": r["host"], "estrategia": r["estrategia"], "ats": r["ats"], "relevantes": 0, "entradas": {}, "compativeis": 0,
                    "por_uf": {}, "vezes_entregou": 0, "sem_vaga_seguidas": 0, "primeira_vez": r["quando"], "atualizado": r["quando"]}})
                g = n["reg"]
                g.update(estrategia=r["estrategia"], ats=r["ats"], atualizado=r["quando"], vezes_entregou=g["vezes_entregou"] + 1,
                         relevantes=max(g["relevantes"], r["relevantes"]), compativeis=max(g["compativeis"], r["compativeis"]))
                for uf, c in r["por_uf"].items(): g["por_uf"][uf] = max(c, g["por_uf"].get(uf, 0))
                slot = d.entrada_slot(r["entrada"], prof)
                if slot: g["entradas"][slot] = r["entrada"]
        for (fk, k), n in sorted(novas.items()):
            ent = mem.setdefault(fk, {"area": n["area"], "pais": n["pais"], "fontes": {}})
            if len(ent["fontes"]) >= d.FONTES_MAX:
                puladas.append(f"{fk} :: {k} (area ja tem {d.FONTES_MAX} fontes)"); continue
            ent["fontes"][k] = n["reg"]
            mud.append(f"fonte restaurada  {fk} :: {k} (entregou em {n['reg']['vezes_entregou']} run(s); relevantes {n['reg']['relevantes']}; "
                       f"entradas {sorted(n['reg']['entradas']) or '-'})")
    print(f"{a.arquivo}: {len(mud)} mudanca(s) para {', '.join(hosts)}{' (dry-run: nada gravado)' if a.dry_run else ''}")
    for m in mud: print("  " + m)
    for p in puladas: print("  nao restaurada   " + p)
    if not a.restaurar_de:
        print(f"  obs.: fontes aprendidas que chegaram a {d.FONTE_SEM_VAGA_MAX} execucoes secas foram APAGADAS pelo motor e nao voltam por aqui; "
              "a busca reaprende quando o site entregar de novo (ou use --restaurar-de <runs.zip>)")
    if a.dry_run or not mud: return
    bak = f"{a.arquivo}.bak-{datetime.datetime.now():%Y%m%d-%H%M%S}"
    shutil.copy2(a.arquivo, bak)
    d.save_cache(mem, a.arquivo)
    print(f"  backup: {bak}")


if __name__ == "__main__":
    main()
