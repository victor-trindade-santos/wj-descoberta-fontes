"""Cassete HTTP para A/B deterministico (HANDOFF 6.6-12, passo 1).

Grava as respostas de descoberta.http() (E3a/E5/E6 e robots.txt) de um run com a demora de cada uma e as toca depois, para dois
modos do motor lerem a mesma "internet". Um arquivo .json.gz por run. O motor nao sabe que esta tocando uma fita: rate_wait,
robots, pre_send e contadores continuam no http(); so o bloco requests.request + leitura do corpo (descoberta._baixar) passa por aqui.

Chave: (metodo, url, data, cabecalhos extras sem segredo, n-esima ocorrencia no run). Os cabecalhos extras entram porque o InHire
usa a mesma URL para todos os tenants (X-Tenant); Authorization/token/chave ficam fora (nao vao para a fita).

Modos:
  gravar            rede ao vivo; grava tudo (fita nova, sobrescreve a anterior)
  tocar             so a fita; chave ausente = ConnectionError("cassete: miss") e conta em `misses`. URL pedida mais vezes que na
                    gravacao (n-esima ocorrencia ausente, mas a URL existe) repete a ultima resposta gravada e conta em `reusadas`
  gravar-faltantes  toca o que a fita tem e grava ao vivo o que falta (une a fita do modo base com as URLs a mais de outro modo)

Tempo no tocar: `ms` = ate os cabecalhos, `ms_total` = ate o fim do corpo, `to` = timeout da gravacao. O timeout do requests e
por operacao (conexao e cada leitura), entao ao vivo a resposta pode chegar com ms > to. So vira Timeout se o timeout de agora
for menor que o gravado e min(ms, to gravado) > timeout de agora (dorme o timeout); senao dorme `ms_total` (cortado em prazo + 1 s,
como a leitura ao vivo). Excecao gravada dorme `ms` (ou o timeout, se estourar pela mesma regra) e levanta a mesma excecao.
"""
import base64, datetime, gzip, json, os, threading, time

import requests
from requests.structures import CaseInsensitiveDict

MODOS = ("gravar", "tocar", "gravar-faltantes")
HEADERS_GRAVADOS = ("Location", "Content-Type")
_SEGREDO = ("auth", "token", "key", "secret", "cookie")
MISS = "cassete: miss"


def _norm(x):
    if x is None: return None
    if isinstance(x, bytes): return x.decode("utf-8", "replace")
    if isinstance(x, str): return x
    return json.dumps(x, ensure_ascii=False, sort_keys=True, default=str)


def chave_base(method, url, data, extra_headers=None):
    hx = {k: v for k, v in (extra_headers or {}).items() if not any(s in k.lower() for s in _SEGREDO)}
    return json.dumps([method.upper(), url, _norm(data), dict(sorted(hx.items())) or None], ensure_ascii=False)


class Cassete:
    def __init__(self, caminho, modo):
        if modo not in MODOS: raise ValueError(f"modo do cassete invalido: {modo} (use {', '.join(MODOS)})")
        self.caminho, self.modo = caminho, modo
        self.lock = threading.Lock()
        self.fita = {}  # chave_base -> {n: entrada}
        self.ocorr = {}  # chave_base -> quantas vezes foi pedida neste run
        self.hits = self.misses = self.gravadas = self.requisicoes = self.reusadas = 0
        self.exemplos_miss = []
        if modo == "tocar" or (modo == "gravar-faltantes" and os.path.exists(caminho)):
            with gzip.open(caminho, "rt", encoding="utf-8") as fh:
                d = json.load(fh)
            self.fita = {k: {int(n): e for n, e in v.items()} for k, v in d["entradas"].items()}

    def resumo(self):
        return {"modo": self.modo, "arquivo": self.caminho, "requisicoes": self.requisicoes, "hits": self.hits,
                "misses": self.misses, "reusadas": self.reusadas, "gravadas": self.gravadas,
                "exemplos_miss": self.exemplos_miss[:20]}

    def salvar(self):
        if self.modo == "tocar": return
        os.makedirs(os.path.dirname(os.path.abspath(self.caminho)), exist_ok=True)
        with self.lock:
            d = {"v": 1, "gravado_em": datetime.datetime.now().isoformat(timespec="seconds"), "modo": self.modo,
                 "entradas": {k: {str(n): e for n, e in v.items()} for k, v in self.fita.items()}}
        tmp = self.caminho + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False)
        os.replace(tmp, self.caminho)

    # ------------------------------------------------------------ uma requisicao
    def baixar(self, vivo, method, url, data, hdrs, to, max_bytes, deadline, extra_headers=None, agora=time.perf_counter):
        """Mesmo contrato de descoberta._baixar: (status, headers, body, cut, encoding) ou excecoes do requests.
        `vivo` = a funcao que vai a rede; `agora` = o relogio do motor (o prazo `deadline` esta nele)."""
        k = chave_base(method, url, data, extra_headers)
        with self.lock:
            n = self.ocorr.get(k, 0); self.ocorr[k] = n + 1
            self.requisicoes += 1
            e = self.fita.get(k, {}).get(n) if self.modo != "gravar" else None
            if e is None and self.modo == "tocar" and self.fita.get(k):
                # a URL foi pedida mais vezes que na gravacao (re-sondagem/retentativa noutra ordem): repete a ultima resposta
                e = self.fita[k][max(self.fita[k])]
                self.reusadas += 1
            if e is not None: self.hits += 1
            elif self.modo == "tocar":
                self.misses += 1
                if len(self.exemplos_miss) < 50: self.exemplos_miss.append(f"{method} {url}" + (f" #{n}" if n else ""))
        if e is not None: return self._tocar(e, to, deadline, agora)
        if self.modo == "tocar": raise requests.exceptions.ConnectionError(MISS)
        return self._gravar(k, n, vivo, method, url, data, hdrs, to, max_bytes, deadline, agora)

    def _gravar(self, k, n, vivo, method, url, data, hdrs, to, max_bytes, deadline, agora):
        t0, marca = agora(), []
        try:
            status, headers, body, cut, enc = vivo(method, url, data, hdrs, to, max_bytes, deadline, _marca=marca)
        except requests.exceptions.RequestException as ex:
            ms = round((agora() - t0) * 1000)
            tipo = ("timeout" if isinstance(ex, requests.exceptions.Timeout) else
                    "conn" if isinstance(ex, requests.exceptions.ConnectionError) else "outra")
            self._guardar(k, n, {"exc": tipo, "classe": type(ex).__name__, "msg": str(ex)[:500], "ms": ms, "to": to})
            raise
        t1 = agora()
        e = {"status": status, "headers": {h: headers[h] for h in HEADERS_GRAVADOS if headers.get(h) is not None},
             "body": base64.b64encode(gzip.compress(body)).decode("ascii"), "cut": cut, "encoding": enc,
             "ms": round(((marca[0] if marca else t1) - t0) * 1000), "ms_total": round((t1 - t0) * 1000), "to": to}
        self._guardar(k, n, e)
        return status, headers, body, cut, enc

    def _guardar(self, k, n, e):
        with self.lock:
            self.fita.setdefault(k, {})[n] = e
            self.gravadas += 1

    @staticmethod
    def _estoura(ms, to, to_gravado):
        """Timeout do requests e por operacao (conexao, cada leitura), nao pelo total: ao vivo a resposta chegou mesmo com
        ms > to_gravado. So vira Timeout se o timeout de agora for menor que o da gravacao e a maior espera possivel nela
        (min(ms, to_gravado)) nao couber nele."""
        return to < to_gravado - 0.05 and min(ms, to_gravado) > to

    @staticmethod
    def _tocar(e, to, deadline, agora):
        t0 = agora()
        to_g = e.get("to") if e.get("to") is not None else to
        if "exc" in e:
            ms = e["ms"] / 1000
            if Cassete._estoura(ms, to, to_g):
                time.sleep(max(0.0, to))
                raise requests.exceptions.Timeout(f"cassete: {e.get('msg') or 'timeout'}")
            time.sleep(max(0.0, ms))
            if e["exc"] == "timeout": raise requests.exceptions.Timeout(f"cassete: {e.get('msg') or 'timeout'}")
            if e["exc"] == "conn": raise requests.exceptions.ConnectionError(e.get("msg") or "cassete: conn")
            cls = getattr(requests.exceptions, e.get("classe") or "", None)
            if not (isinstance(cls, type) and issubclass(cls, requests.exceptions.RequestException)):
                cls = requests.exceptions.RequestException
            raise cls(e.get("msg") or "cassete")
        ms_h, ms_t = e["ms"] / 1000, max(e["ms"], e.get("ms_total", e["ms"])) / 1000
        if Cassete._estoura(ms_h, to, to_g):
            time.sleep(max(0.0, to))
            raise requests.exceptions.Timeout("cassete: timeout (gravado em %.1f s)" % ms_h)
        body, cut = gzip.decompress(base64.b64decode(e["body"])), bool(e.get("cut"))
        fim = ms_t
        if deadline is not None and ms_t > ms_h and t0 + ms_t > deadline + 1:
            # a leitura ao vivo para em prazo + 1 s: corta o corpo na mesma proporcao do tempo de leitura,
            # arredondado para cima em pedacos de 64 KB (ao vivo o pedaco ja lido e mantido; no minimo 1)
            fim = max(ms_h, deadline + 1 - t0)
            n = int(len(body) * (fim - ms_h) / (ms_t - ms_h))
            n = max(65536, -(-n // 65536) * 65536)
            body, cut = body[:n], True
        time.sleep(max(0.0, fim - (agora() - t0)))
        return e["status"], CaseInsensitiveDict(e.get("headers") or {}), body, cut, e.get("encoding")
