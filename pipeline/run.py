"""Run one connector end to end: fetch -> store raw -> normalize -> upsert -> resolve missing."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from types import ModuleType

from connectors import (
    al_adeca,
    al_adem,
    al_dot,
    ar_adem,
    ar_aedc,
    ar_anrd,
    ar_ardot,
    ar_ooo,
    az_parks,
    ca_grants,
    ct_deep,
    ct_demhs,
    ct_doh,
    ct_dot,
    de_deldot,
    de_dema,
    de_dnrec,
    de_dsha,
    fl_dep,
    fl_dos,
    ga_dca,
    grants_gov,
    il_csfa,
    in_indot,
    in_ocra,
    ks_commerce,
    ky_dlg,
    ky_dlgfed,
    ky_eec,
    ky_kia,
    ky_tc,
    la_ocd,
    ma_onestop,
    md_commerce,
    md_dhcd,
    md_dnr,
    md_mde,
    md_mdem,
    md_mdot,
    md_mea,
    md_mht,
    mo_ded,
    mo_dnr,
    mo_modot,
    mo_parks,
    mo_sema,
    ms_mda,
    nc_grants,
    nd_commerce,
    nd_des,
    nd_dot,
    nd_parks,
    ne_ded,
    ne_dot,
    ne_dwee,
    ne_nifa,
    nj_dca_sage,
    nm_dfa,
    ny_sfs,
    ok_commerce,
    or_biz,
    pa_grants,
    sam_assistance_listings,
    sc_commerce,
    sc_ria,
    sd_danr,
    sd_dot,
    sd_goed,
    tn_ecd,
    tn_tdot,
    tx_egrants,
    va_dcjs,
    va_dcr,
    va_dhcd,
    va_vdot,
    vt_accd,
    vt_fpr,
    vt_vem,
    vt_vtrans,
    wa_fund_directory,
    wa_fundhub,
    webgrants,
    wi_doa,
    wv_grants,
)
from pipeline.upsert import mark_missing, upsert

CONNECTORS: dict[str, ModuleType] = {
    "grants_gov": grants_gov,
    "sam_assistance_listings": sam_assistance_listings,
    "md_dhcd": md_dhcd,
    "md_commerce": md_commerce,
    "md_mht": md_mht,
    "md_mea": md_mea,
    "md_dnr": md_dnr,
    "md_mdem": md_mdem,
    "md_mdot": md_mdot,
    "md_mde": md_mde,
    "pa_grants": pa_grants,
    "wv_grants": wv_grants,
    "ca_grants": ca_grants,
    "il_csfa": il_csfa,
    "webgrants": webgrants,
    "tx_egrants": tx_egrants,
    "nj_dca_sage": nj_dca_sage,
    "ny_sfs": ny_sfs,
    "nm_dfa": nm_dfa,
    "va_dcjs": va_dcjs,
    "va_dhcd": va_dhcd,
    "va_dcr": va_dcr,
    "va_vdot": va_vdot,
    "de_dnrec": de_dnrec,
    "de_dema": de_dema,
    "de_deldot": de_deldot,
    "de_dsha": de_dsha,
    "ma_onestop": ma_onestop,
    "or_biz": or_biz,
    "nc_grants": nc_grants,
    "wa_fund_directory": wa_fund_directory,
    "wa_fundhub": wa_fundhub,
    "ky_dlg": ky_dlg,
    "vt_accd": vt_accd,
    "vt_vtrans": vt_vtrans,
    "vt_fpr": vt_fpr,
    "vt_vem": vt_vem,
    "ct_doh": ct_doh,
    "ct_dot": ct_dot,
    "ct_deep": ct_deep,
    "ct_demhs": ct_demhs,
    "nd_commerce": nd_commerce,
    "nd_dot": nd_dot,
    "nd_des": nd_des,
    "nd_parks": nd_parks,
    "ky_dlgfed": ky_dlgfed,
    "ky_tc": ky_tc,
    "ky_eec": ky_eec,
    "ky_kia": ky_kia,
    "mo_ded": mo_ded,
    "mo_dnr": mo_dnr,
    "mo_modot": mo_modot,
    "mo_parks": mo_parks,
    "mo_sema": mo_sema,
    "ne_ded": ne_ded,
    "ne_dot": ne_dot,
    "ne_dwee": ne_dwee,
    "ne_nifa": ne_nifa,
    "ar_anrd": ar_anrd,
    "ar_adem": ar_adem,
    "ar_ooo": ar_ooo,
    "ar_aedc": ar_aedc,
    "ar_ardot": ar_ardot,
    "sd_goed": sd_goed,
    "sd_dot": sd_dot,
    "sd_danr": sd_danr,
    "az_parks": az_parks,
    "tn_ecd": tn_ecd,
    "tn_tdot": tn_tdot,
    "al_adeca": al_adeca,
    "al_adem": al_adem,
    "al_dot": al_dot,
    "ms_mda": ms_mda,
    "in_ocra": in_ocra,
    "in_indot": in_indot,
    "ga_dca": ga_dca,
    "sc_commerce": sc_commerce,
    "sc_ria": sc_ria,
    "wi_doa": wi_doa,
    "fl_dos": fl_dos,
    "fl_dep": fl_dep,
    "ok_commerce": ok_commerce,
    "ks_commerce": ks_commerce,
    "la_ocd": la_ocd,
}


def utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_prior(conn: sqlite3.Connection, name: str) -> dict[str, dict]:
    """Last stored raw payload per source record, so a connector can skip refetching what has not moved."""
    return {
        r["source_id"]: json.loads(r["payload"])
        for r in conn.execute("SELECT source_id, payload FROM raw_record WHERE source_connector = ?", (name,))
    }


def run_connector(name: str, conn: sqlite3.Connection, limit: int | None = None) -> int:
    """Returns the run id. With `limit`, the missing-record check is skipped: a partial fetch
    says nothing about what disappeared."""
    connector = CONNECTORS[name]
    now = utcnow()
    cur = conn.execute(
        "INSERT INTO run (connector, started_at, status) VALUES (?, ?, 'running')", (name, now)
    )
    run_id = cur.lastrowid
    conn.commit()
    try:
        raws = connector.fetch(limit=limit, prior=load_prior(conn, name))
        conn.executemany(
            "INSERT INTO raw_record (source_connector, source_id, fetched_at, payload) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(source_connector, source_id) DO UPDATE SET fetched_at = excluded.fetched_at,"
            " payload = excluded.payload",
            [(r.source_connector, r.source_id, now, json.dumps(r.payload, ensure_ascii=False)) for r in raws],
        )
        programs = [connector.normalize(r) for r in raws]
        counts = upsert(conn, run_id, programs, now)
        fallbacks = getattr(getattr(connector, "SITE", None), "last_fallbacks", None)
        fb_count = sum(n for _, _, n in fallbacks) if fallbacks is not None else None
        fb_note = "; ".join(f"{slug} {why}" for slug, why, _ in fallbacks) if fallbacks else None
        missing = 0
        if limit is None:
            seen = {p.source_id for p in programs}
            missing = mark_missing(conn, run_id, name, seen, connector.resolve_missing, now)
        conn.execute(
            "UPDATE run SET finished_at = ?, status = 'ok', fetched_count = ?, added_count = ?,"
            " changed_count = ?, missing_count = ?, fallback_count = ?, fallback_note = ? WHERE id = ?",
            (utcnow(), len(raws), counts["added"], counts["changed"], missing, fb_count, fb_note, run_id),
        )
        conn.commit()
    except Exception as exc:  # noqa: BLE001 - record the failure, then re-raise
        conn.execute(
            "UPDATE run SET finished_at = ?, status = 'failed', error = ? WHERE id = ?",
            (utcnow(), f"{type(exc).__name__}: {exc}", run_id),
        )
        conn.commit()
        raise
    return run_id
