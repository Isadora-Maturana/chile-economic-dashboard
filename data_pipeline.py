"""Official BCCh BDE observations. Never log request URLs or credentials."""
from __future__ import annotations

import csv
import io
import json
import math
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

START = date(2001, 1, 1)
CENTRAL = ZoneInfo("America/Chicago")
ENDPOINT = "https://si3.bcentral.cl/SieteRestWS/SieteRestWS.ashx"
SEARCH = "https://si3.bcentral.cl/Search/Buscar/Index/?st="


def specification(key, title, code, frequency, unit, source, note, why, **extra):
    return dict(key=key, title=title, code=code, frequency=frequency,
                unit=unit, source=source, note=note, why=why,
                source_url=SEARCH + code, **extra)


INDICATORS = [
    specification("gdp", "Real GDP growth", "F032.PIB.FLU.R.CLP.EP18.Z.Z.0.T",
                  "Quarterly", "% year over year", "Banco Central de Chile",
                  "100 × (real GDP / real GDP in the same quarter a year earlier − 1). "
                  "Chained volume, reference 2018; original series, not seasonally adjusted. "
                  "Quarter labels refer to the whole quarter, not a daily observation.",
                  "Demand and economic cycle: useful for sales, lending and investment planning.",
                  transform="yoy", raw_unit="Billions of chained CLP, reference 2018"),
    specification("inflation", "CPI inflation", "F074.IPC.V12.Z.EP23.C.M",
                  "Monthly", "% year over year", "INE, via Banco Central de Chile BDE",
                  "Published 12-month change in headline CPI; no additional growth calculation. "
                  "Before January 2011, the separately identified official historical inflation "
                  "series is used. CPI baskets and reference bases change over time.",
                  "Purchasing power, pricing pressure and the interest-rate outlook.",
                  history_code="F074.IPC.IND.Z.EP09.C.M", join="2011-01-01"),
    specification("unemployment", "Unemployment", "F049.DES.TAS.INE9.10.M",
                  "Monthly release · rolling 3 months", "% of labour force",
                  "INE, via Banco Central de Chile BDE",
                  "National unemployment rate, not seasonally adjusted. Each observation is a "
                  "three-month moving quarter, labelled by its ending month. Current ENE series "
                  "begins in March 2010; the earlier survey is not spliced into it.",
                  "Household income, consumer demand and credit risk."),
    specification("tpm", "Policy rate · TPM", "F022.TPM.TIN.D001.NO.Z.D",
                  "Daily", "% per year", "Banco Central de Chile",
                  "Official policy target. Only the nominal regime from 9 August 2001 is shown. "
                  "The earlier UF-indexed target is excluded because its definition differs. "
                  "No artificial weekend observations are added.",
                  "Funding costs, loan pricing and monetary policy.", min_date="2001-08-09"),
    specification("bond", "10-year government yield", "F022.BTP.TIN.AN10.NO.Z.D",
                  "Auction dates · irregular", "% per year", "Banco Central de Chile · Treasury BTP auctions",
                  "Nominal CLP Treasury BTP 10-year auction yield, annual basis 365 days. "
                  "Dots are actual auction observations, not a continuous daily secondary-market "
                  "quote. Latest means latest available auction; no interpolation. Available from 2007.",
                  "Long-term CLP borrowing conditions and investment discount rates."),
    specification("fx", "USD/CLP exchange rate", "F073.TCO.PRE.Z.D",
                  "Daily", "CLP per USD", "Banco Central de Chile",
                  "Dólar observado: Chilean pesos per 1 US dollar. A higher value means a weaker "
                  "peso against the dollar. Actual currency units, with no rebasing or inversion. "
                  "This is the official observed rate, not a live trading quote.",
                  "Import costs, export receipts and foreign-currency exposures."),
    specification("copper", "Copper price · LME", "F019.PPB.PRE.100.D",
                  "Daily; monthly before October 2012", "USD per lb",
                  "Banco Central de Chile BDE · LME copper settlement",
                  "Refined copper Grade A settlement, USD per pound; no unit conversion. "
                  "Monthly historical averages through September 2012 and daily observations "
                  "from October 2012 are separate chart segments. Monthly values are never "
                  "repeated as daily data. Copper is a price KPI, not Chilean copper production.",
                  "Mining revenues, Chile's export income and external conditions.",
                  history_code="F019.PPB.PRE.40.M", join="2012-10-01"),
    specification("imacec", "Economic activity · IMACEC", "F032.IMC.IND.Z.Z.EP18.Z.Z.0.M",
                  "Monthly", "% year over year", "Banco Central de Chile",
                  "100 × (IMACEC / IMACEC in the same month a year earlier − 1). "
                  "Original linked volume index, 2018 = 100; not seasonally adjusted. "
                  "The original index is included in the downloaded inputs.",
                  "A more frequent signal of economic activity than quarterly GDP.",
                  transform="yoy", raw_unit="Index, 2018 = 100"),
]


def cutoff_date(now=None):
    now = now or datetime.now(timezone.utc)
    return now.astimezone(CENTRAL).date() - timedelta(days=1)


def scheduled_hour(now=None):
    return (now or datetime.now(timezone.utc)).astimezone(CENTRAL).hour == 8


def parse_response(payload, expected_code, cutoff):
    if str(payload.get("Codigo", "0")) != "0":
        # Provider text can echo the request/token; deliberately do not include it.
        raise ValueError("BCCh rejected the query. Check token activation, expiry and series code.")
    series = payload.get("Series") or {}
    if not isinstance(series, dict) or series.get("seriesId") != expected_code:
        raise ValueError("BCCh returned an unexpected series identifier.")
    result = {}
    for obs in series.get("Obs") or []:
        if obs.get("statusCode") != "OK":
            continue
        try:
            day = datetime.strptime(obs["indexDateString"], "%d-%m-%Y").date()
            value = float(obs["value"])
        except (ValueError, TypeError, KeyError):
            continue
        if day <= cutoff and math.isfinite(value):
            result[day.isoformat()] = value
    if not result:
        raise ValueError("BCCh returned no valid observations for this series.")
    return result


def fetch_series(session, token, code, cutoff):
    params = dict(token=token, function="GetSeries", timeseries=code,
                  firstdate="2000-01-01", lastdate=cutoff.isoformat())
    for attempt in range(3):
        try:
            response = session.get(ENDPOINT, params=params, timeout=(15, 90))
            if response.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            if response.status_code != 200:
                raise ValueError(f"BCCh HTTP {response.status_code}; request details withheld.")
            return parse_response(response.json(), code, cutoff)
        except requests.RequestException:
            # Requests exceptions include the complete URL, which contains a token.
            if attempt == 2:
                raise ValueError("BCCh connection failed after three attempts; check availability.") from None
            time.sleep(2 ** attempt)
        except (json.JSONDecodeError, requests.exceptions.JSONDecodeError):
            raise ValueError("BCCh returned an invalid JSON response.") from None
    raise ValueError("BCCh remained unavailable after three attempts.")


def transformed_rows(spec, current, historical=None):
    rows = []
    series = []
    if historical is not None:
        series.append((spec["history_code"], historical, "Historical", True))
    series.append((spec["code"], current, "Current", False))
    for code, values, segment, is_history in series:
        for day, raw in sorted(values.items()):
            if day < max(START.isoformat(), spec.get("min_date", "2001-01-01")):
                continue
            if spec.get("join") and ((is_history and day >= spec["join"]) or
                                     (not is_history and day < spec["join"])):
                continue
            value, lag = raw, None
            if spec.get("transform") == "yoy":
                # Match the calendar period, never simply shift 12 rows across missing months.
                old_day = f"{int(day[:4]) - 1:04d}{day[4:]}"
                lag = values.get(old_day)
                value = 100 * (raw / lag - 1) if lag and lag > 0 else None
            if value is None or not math.isfinite(value):
                continue
            rows.append(dict(date=day, value=value, raw_value=raw, year_ago_value=lag,
                             series_code=code, segment=segment))
    return sorted(rows, key=lambda row: row["date"])


def refresh(token, previous=None, now=None):
    if not token or not token.strip():
        raise ValueError("BCCH_API_TOKEN is missing. Add it to private secrets, never to source files.")
    now = now or datetime.now(timezone.utc)
    cutoff = cutoff_date(now)
    old = (previous or {}).get("indicators", {})
    output = dict(schema_version=1, attempted_at=now.isoformat(), cutoff=cutoff.isoformat(),
                  indicators={}, all_ok=True)
    with requests.Session() as session:
        session.headers.update({"User-Agent": "ChileEconomicDashboard/1.0"})
        for spec in INDICATORS:
            item = dict(spec)
            try:
                current = fetch_series(session, token.strip(), spec["code"], cutoff)
                time.sleep(0.35)
                history = None
                if spec.get("history_code"):
                    history = fetch_series(session, token.strip(), spec["history_code"], cutoff)
                    time.sleep(0.35)
                rows = transformed_rows(spec, current, history)
                if not rows:
                    raise ValueError("No valid observations remain after applying the indicator definition.")
                item.update(rows=rows, fetched_at=now.isoformat(), status="ok", error=None)
            except ValueError as exc:
                output["all_ok"] = False
                saved = old.get(spec["key"], {})
                item.update(rows=saved.get("rows", []), fetched_at=saved.get("fetched_at"),
                            status="stale" if saved.get("rows") else "unavailable", error=str(exc))
            output["indicators"][spec["key"]] = item
    return output


def csv_text(snapshot):
    stream = io.StringIO(newline="")
    fields = ["indicator", "observation_date", "value", "unit", "frequency", "raw_value",
              "raw_unit", "year_ago_value", "series_code", "segment", "source", "source_url",
              "last_successful_fetch_utc", "status", "cutoff_date"]
    writer = csv.DictWriter(stream, fields)
    writer.writeheader()
    for item in snapshot.get("indicators", {}).values():
        for row in item.get("rows", []):
            writer.writerow(dict(indicator=item["title"], observation_date=row["date"],
                value=row["value"], unit=item["unit"], frequency=(
                    ("Monthly" if row["segment"] == "Historical" else "Daily")
                    if item["key"] == "copper" else item["frequency"]),
                raw_value=row["raw_value"], raw_unit=item.get("raw_unit", item["unit"]),
                year_ago_value=row.get("year_ago_value"), series_code=row["series_code"],
                segment=row["segment"], source=item["source"], source_url=SEARCH + row["series_code"],
                last_successful_fetch_utc=item.get("fetched_at"), status=item["status"],
                cutoff_date=snapshot.get("cutoff")))
    return stream.getvalue()


def main():
    root = Path(__file__).resolve().parent
    target = root / "data" / "latest.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.exists() else None
    snapshot = refresh(os.environ.get("BCCH_API_TOKEN", ""), previous)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(snapshot, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temp.replace(target)
    (target.parent / "observations.csv").write_text(csv_text(snapshot), encoding="utf-8-sig")
    for key, item in snapshot["indicators"].items():
        print(f"{key}: {item['status']} ({len(item['rows'])} observations)")
    # Workflow commits partial results first and then flags the failed fetch visibly.
    print("Refresh finished." if snapshot["all_ok"] else "Some series failed; retained last good data.")


if __name__ == "__main__":
    main()
