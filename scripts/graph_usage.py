#!/usr/bin/env python3
"""Agregador seguro dos cabecalhos de uso da Graph API (X-App-Usage, X-Business-Use-Case-Usage, X-Page-Usage).

Le SOMENTE os cabecalhos das respostas que o coletor ja recebe (nenhuma requisicao adicional) e guarda apenas indicadores
agregados por execucao. Nunca guarda token, URL, cabecalho completo, IDs (aplicativo, conta, pagina, empresa) nem corpo.
Cabecalho ausente/ilegivel = N/D (None); nunca zero. Qualquer falha aqui e engolida: nao pode interromper uma coleta valida.

Estrutura gravada em runs[-1]["meta_usage"] (esquema 1):
  {"schema": 1, "observado_em": ISO|None, "respostas": N, "respostas_com_cabecalho": n, "respostas_ilegiveis": k,
   "app":  {"respostas", "call_count_max", "total_cputime_max", "total_time_max"} | None,
   "page": {...} | None,
   "business_use_case": {"respostas": b, "tipos": {"<tipo>": {"respostas", "call_count_max", "total_cputime_max",
            "total_time_max", "tempo_recuperacao_max_min"}}} | None}
Cada *_max e numero (inclui 0 legitimo) ou None (N/D)."""
import json
import math
import re

SCHEMA = 1
METRICAS = ("call_count", "total_cputime", "total_time")
MAX_PERCENTUAL = 10000        # valor implausivel acima disto e descartado (N/D)
MAX_TIPOS = 20
TIPO_SEGURO = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
CABECALHOS = {"app": "x-app-usage", "page": "x-page-usage", "business_use_case": "x-business-use-case-usage"}


def _numero(valor):
    """Percentual/minutos validos: inteiro ou decimal finito >= 0 (booleano e texto nao valem)."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    if valor < 0 or valor > MAX_PERCENTUAL:
        return None
    return valor


def _maior(atual, novo):
    return novo if atual is None or (novo is not None and novo > atual) else atual


def _bloco_vazio():
    return {"respostas": 0, **{m + "_max": None for m in METRICAS}}


def _acumular(bloco, item):
    bloco["respostas"] += 1
    for m in METRICAS:
        bloco[m + "_max"] = _maior(bloco[m + "_max"], _numero(item.get(m)))


class UsageAggregator:
    def __init__(self, relogio=None):
        self._relogio = relogio
        self.respostas = 0
        self.com_cabecalho = 0
        self.ilegiveis = 0
        self.observado_em = None
        self.app = None
        self.page = None
        self.bus = None          # {"respostas": n, "tipos": {tipo: bloco}}

    @staticmethod
    def _cabecalho(headers, nome):
        """Valor textual do cabecalho (sem diferenciar maiusculas) ou None. Aceita qualquer mapeamento; nada alem de str vale."""
        try:
            valor = headers.get(nome)
            if valor is None:
                for chave in headers:
                    if isinstance(chave, str) and chave.lower() == nome:
                        valor = headers[chave]
                        break
        except Exception:
            return None
        return valor if isinstance(valor, str) and valor.strip() else None

    def observe(self, headers):
        """Registra uma resposta. Nunca levanta excecao."""
        try:
            self._observe(headers)
        except Exception:
            self.ilegiveis += 1

    def _observe(self, headers):
        self.respostas += 1
        encontrou = ilegivel = False
        for categoria, nome in CABECALHOS.items():
            texto = self._cabecalho(headers, nome)
            if texto is None:
                continue
            try:
                dado = json.loads(texto)
            except (ValueError, RecursionError):
                ilegivel = True
                continue
            if categoria == "business_use_case":
                if self._acumular_bus(dado):
                    encontrou = True
                else:
                    ilegivel = True
            elif isinstance(dado, dict):
                bloco = getattr(self, categoria) or _bloco_vazio()
                _acumular(bloco, dado)
                setattr(self, categoria, bloco)
                encontrou = True
            else:
                ilegivel = True
        if ilegivel:
            self.ilegiveis += 1
        if encontrou:
            self.com_cabecalho += 1
            if self._relogio is not None:
                self.observado_em = self._relogio()

    def _acumular_bus(self, dado):
        """Descarta as chaves (IDs de conta); agrega por `type` seguro. Devolve False se a estrutura nao for reconhecivel."""
        if not isinstance(dado, dict):
            return False
        itens = [i for lista in dado.values() if isinstance(lista, list) for i in lista if isinstance(i, dict)]
        if not itens:
            return False
        bus = self.bus or {"respostas": 0, "tipos": {}}
        bus["respostas"] += 1
        for item in itens:
            tipo = item.get("type")
            tipo = tipo if isinstance(tipo, str) and TIPO_SEGURO.match(tipo) else "outro"
            if tipo not in bus["tipos"] and len(bus["tipos"]) >= MAX_TIPOS:
                tipo = "outro"
            bloco = bus["tipos"].setdefault(tipo, {**_bloco_vazio(), "tempo_recuperacao_max_min": None})
            _acumular(bloco, item)
            bloco["tempo_recuperacao_max_min"] = _maior(bloco["tempo_recuperacao_max_min"], _numero(item.get("estimated_time_to_regain_access")))
        self.bus = bus
        return True

    def summary(self):
        return {"schema": SCHEMA, "observado_em": self.observado_em, "respostas": self.respostas,
                "respostas_com_cabecalho": self.com_cabecalho, "respostas_ilegiveis": self.ilegiveis,
                "app": self.app, "page": self.page,
                "business_use_case": {"respostas": self.bus["respostas"], "tipos": dict(sorted(self.bus["tipos"].items()))} if self.bus else None}
