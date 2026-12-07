"""Формирование итоговых отчётов: TXT (для чтения), CSV (таблицы), JSON (машиночитаемо)."""
import json
from datetime import datetime
from pathlib import Path


def _table(df, columns):
    cols = [c for c in columns if c in df.columns]
    if not cols:
        return "(нет данных)"
    return df[cols].to_string(index=False, float_format=lambda x: f"{x:,.4f}")


def save_report(summary, drawdowns, volume_dynamics, output_dir, ai_result=None, meta=None):
    """Сохранить report.txt, summary.csv и report.json. Вернуть путь к TXT."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    meta = meta or {}
    now = datetime.now().astimezone()

    # --- CSV со сводной таблицей ---
    summary.to_csv(out / "summary.csv", index=False)

    # --- JSON (машиночитаемый отчёт) ---
    json_payload = {
        "generated_at": now.isoformat(),
        "data_source": "Binance (публичный /api/v3/klines, без API-ключа)",
        "period": meta.get("period"),
        "assets": list(summary["coin"]) if not summary.empty else [],
        "summary": json.loads(summary.to_json(orient="records", force_ascii=False)),
        "max_drawdown": json.loads(drawdowns.to_json(orient="records", force_ascii=False))
            if drawdowns is not None and not drawdowns.empty else [],
        "volume_dynamics_usdt": json.loads(volume_dynamics.to_json(orient="records", force_ascii=False))
            if volume_dynamics is not None and not volume_dynamics.empty else [],
        "ai_analysis": _ai_payload(ai_result),
    }
    (out / "report.json").write_text(
        json.dumps(json_payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    # --- TXT ---
    lines = [
        "CRYPTOANALYTICS — ИТОГОВЫЙ ОТЧЁТ",
        f"Дата формирования: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
        f"Источник данных: {json_payload['data_source']}",
    ]
    if meta.get("period"):
        lines.append(f"Период: {meta['period']}")
    lines += [
        "",
        "1. СРАВНИТЕЛЬНАЯ СТАТИСТИКА",
        _table(summary, ["coin", "start_price_usd", "latest_price_usd",
                         "change_period_pct", "average_daily_return_pct",
                         "volatility_pct", "max_drawdown_pct"]),
        "",
        "2. ЦЕНЫ И ОБОРОТ ТОРГОВ (USDT)",
        _table(summary, ["coin", "min_price_usd", "average_price_usd", "max_price_usd",
                         "average_quote_volume_usd", "latest_quote_volume_usd",
                         "quote_volume_change_pct"]),
        "",
        "3. МАКСИМАЛЬНЫЕ ПРОСАДКИ",
        _table(drawdowns, ["coin", "max_drawdown_pct"]),
        "",
        "4. ДИНАМИКА ОБОРОТА ТОРГОВ (USDT)",
        _table(volume_dynamics, ["coin", "first_half_avg_usd", "second_half_avg_usd", "trend_pct"]),
        "",
        "5. ГРАФИКИ",
        "results/charts/price_dynamics.png  — динамика цен (нормализация к 100)",
        "results/charts/period_return.png   — доходность за период",
        "results/charts/volatility.png      — волатильность дневной доходности",
        "results/charts/trading_volume.png  — динамика оборота в USDT",
        "results/charts/max_drawdown.png    — максимальная просадка",
        "results/charts/risk_return.png     — риск/доходность (волатильность vs доходность)",
        "results/charts/drawdown_curve.png  — кривая просадки во времени",
        "Расширенная галерея: results/chart_gallery/index.html",
        "",
        "6. ИИ-АНАЛИЗ",
    ]
    lines += _ai_text(ai_result)
    lines += [
        "",
        "7. ОГРАНИЧЕНИЯ",
        "Показатели описывают только выбранный исторический период.",
        "Binance — единственный источник рыночных данных (публичные endpoints без ключа).",
        "Волатильность — стандартное отклонение дневной доходности (ddof=1).",
        "Результаты не являются финансовой рекомендацией или прогнозом.",
    ]
    path = out / "report.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _ai_payload(ai_result):
    if not ai_result:
        return None
    stages = ai_result.get("stages")
    if stages:
        return {
            "architecture": "two-stage",
            "stage1": _stage_payload(stages.get("stage1")),
            "stage2": _stage_payload(stages.get("stage2")),
            "validation": ai_result.get("validation"),
            "stage2_verdict": ai_result.get("stage2_verdict"),
            "history_file": ai_result.get("history_file"),
        }
    # Совместимость со старой историей
    return {
        "provider": ai_result.get("provider"),
        "answered_models": list(ai_result.get("models", {})),
        "comparison": ai_result.get("comparison"),
        "validation": ai_result.get("validation"),
        "errors": ai_result.get("errors"),
        "history_file": ai_result.get("history_file"),
    }


def _stage_payload(stage):
    if not stage:
        return None
    return {
        "role": stage.get("role"),
        "provider": stage.get("provider"),
        "model": stage.get("model"),
        "status": stage.get("status"),
        "latency_s": stage.get("latency_s"),
        "answer": stage.get("answer"),
        "error": stage.get("error"),
    }


def _ai_text(ai_result):
    if not ai_result:
        return ["ИИ-анализ не запускался. Запустите пункт меню 6 "
                "при наличии ключей провайдеров в .env."]
    stages = ai_result.get("stages")
    lines = []
    if stages:
        titles = {"stage1": "ЭТАП 1 — АНАЛИЗ", "stage2": "ЭТАП 2 — ПРОВЕРКА"}
        for key in ("stage1", "stage2"):
            st = stages.get(key) or {}
            lines.append(f"\n{titles[key]}: {st.get('provider')} · {st.get('model')} "
                         f"[{st.get('status')}]")
            ans = st.get("answer") or {}
            if st.get("status") == "ok":
                for f in ("summary", "strongest_asset", "weakest_asset",
                          "highest_volatility_asset", "verdict", "comment", "confidence"):
                    if ans.get(f) not in (None, ""):
                        lines.append(f"  {f}: {ans.get(f)}")
            else:
                err = st.get("error") or {}
                lines.append(f"  ✗ {err.get('kind')}: {err.get('message')}")
        validation = ai_result.get("validation", [])
        if validation:
            lines.append("\nСверка ответа этапа 1 с расчётами программы:")
            for item in validation:
                lines.append(f"  {item['field']}: {item['status']} "
                             f"(модель={item['model_value']}, расчёт={item['computed_value']})")
        verdict = ai_result.get("stage2_verdict") or {}
        if verdict:
            lines.append(f"\nВердикт этапа 2: {verdict.get('verdict')} — "
                         f"{verdict.get('comment', '')}")
        lines.append(f"\nПолная история ИИ: {ai_result.get('history_file', '—')}")
        return lines

    # Совместимость со старой историей (две модели одного провайдера)
    for model_id, answer in ai_result.get("models", {}).items():
        lines.append(f"\nМодель: {model_id}")
        lines.append(f"  Краткий вывод: {answer.get('summary', '—')}")
        lines.append(f"  Сильнейший актив: {answer.get('strongest_asset', '—')}")
        lines.append(f"  Слабейший актив: {answer.get('weakest_asset', '—')}")
        lines.append(f"  Наибольшая волатильность: {answer.get('highest_volatility_asset', '—')}")
    for model_id, err in (ai_result.get("errors") or {}).items():
        lines.append(f"  {model_id}: {err.get('kind')} — {err.get('message')}")
    lines.append(f"\nПолная история ИИ: {ai_result.get('history_file', '—')}")
    return lines
