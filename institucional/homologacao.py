"""Homologação, retificação e fechamento. Só grava como 'homologated' com aprovador e data; coleta parcial nunca homologa."""

APPROVER = "Ascom (decisão institucional de 2026-12-19)"


def count_inventory(cur, network, kind, year, authorship=None):
    q = """select count(*) from inst_core.publication where network=%s and kind=%s and extract(year from published_date_belem)=%s and inclusion_status='included'"""
    a = [network, kind, year]
    if authorship:
        q += " and authorship_class = any(%s)"; a.append(list(authorship))
    cur.execute(q, a)
    return cur.fetchone()[0]


def propose(cur, indicator, network, fmt, period_type, label, value, technical, source, coverage=None, justification=None, *,
            metric_key=None, method=None, method_evidence=None, treatment=None, unique_criterion=None, coverage_status=None, coverage_pct=None):
    """Registra proposta (pendente). Nunca homologa. A metodologia (método de agregação, métrica, critério de unicidade,
    cobertura) é validada no banco no momento da homologação; proposta sem método não pode ser homologada."""
    cur.execute("""insert into inst_hom.homologation(indicator, network, format, period_type, period_label, value, coverage, technical_status, institutional_status, source, extracted_at, justification,
                       metric_key, aggregation_method, method_evidence, institutional_treatment, unique_criterion, coverage_status, coverage_pct)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,'pending',%s,now(),%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                (indicator, network, fmt, period_type, label, value, coverage, technical, source, justification,
                 metric_key, method, method_evidence, treatment, unique_criterion, coverage_status, coverage_pct))
    return cur.fetchone()[0]


def homologate(cur, hom_id, approved_by=APPROVER, approved_at=None):
    """Homologa uma proposta pendente (exige aprovador). Pendente não é imutável; homologado passa a ser."""
    cur.execute("update inst_hom.homologation set institutional_status='homologated', approved_by=%s, approved_at=coalesce(%s, now()) where id=%s and institutional_status='pending'",
                (approved_by, approved_at, hom_id))
    return cur.rowcount == 1


def close_period(cur, period_type, label, closed_by):
    cur.execute("insert into inst_hom.period_closure(period_type, period_label, closed_by) values (%s,%s,%s)", (period_type, label, closed_by))
