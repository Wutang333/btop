from pathlib import Path
from typing import Any

from app.crawler.client import AtwikiClient, REF_URLS
from app.db.repository import Repository
from app.parsers.custom_parts_parser import parse_custom_parts
from app.parsers.enhancement_master_parser import parse_enhancement_master
from app.parsers.extension_skills_parser import parse_extension_skills
from app.parsers.ms_parser import parse_ms_list, parse_ms_page


def sync_references(
    repo: Repository,
    client: AtwikiClient,
    force_refresh: bool = False,
) -> dict[str, Any]:
    run_id = repo.create_crawl_run("refs")
    inserted_parts = 0
    changed_parts = 0
    errors = 0
    processed = 0

    try:
        # 1. Custom parts
        try:
            cp_html = client.fetch_html("custom_parts", REF_URLS["custom_parts"], force_refresh=force_refresh)
            parts = parse_custom_parts(cp_html, apply_overrides=True)
            for p in parts:
                st = repo.upsert_custom_part(p, commit=False)
                if st == "inserted":
                    inserted_parts += 1
                elif st == "changed":
                    changed_parts += 1
            repo.conn.commit()
            processed += len(parts)
        except Exception as exc:
            errors += 1
            repo.record_crawl_error(run_id, REF_URLS["custom_parts"], type(exc).__name__, str(exc))

        # 2. Extension skills
        try:
            ext_html = client.fetch_html("ext_skill", REF_URLS["ext_skill"], force_refresh=force_refresh)
            skills = parse_extension_skills(ext_html)
            repo.upsert_extension_skills(skills)
            processed += len(skills)
        except Exception as exc:
            errors += 1
            repo.record_crawl_error(run_id, REF_URLS["ext_skill"], type(exc).__name__, str(exc))

        # 3. Enhancement master
        try:
            enh_html = client.fetch_html("enhance_detail", REF_URLS["enhance_detail"], force_refresh=force_refresh)
            enh_items = parse_enhancement_master(enh_html)
            repo.upsert_enhancement_master(enh_items)
            processed += len(enh_items)
        except Exception as exc:
            errors += 1
            repo.record_crawl_error(run_id, REF_URLS["enhance_detail"], type(exc).__name__, str(exc))

        status = "success" if errors == 0 else "partial_error"
        repo.finish_crawl_run(run_id, status, processed, inserted_parts, changed_parts, errors)
        return {
            "run_id": run_id,
            "status": status,
            "processed": processed,
            "inserted_parts": inserted_parts,
            "changed_parts": changed_parts,
            "errors": errors,
        }
    except Exception as exc:
        repo.record_crawl_error(run_id, "refs", type(exc).__name__, str(exc))
        repo.finish_crawl_run(run_id, "failed", processed, inserted_parts, changed_parts, errors + 1)
        raise


def sync_ms(
    repo: Repository,
    client: AtwikiClient,
    page_ids: list[str] | None = None,
    force_refresh: bool = False,
    limit: int | None = None,
) -> dict[str, Any]:
    run_id = repo.create_crawl_run("ms" if not page_ids else f"ms:{','.join(page_ids[:3])}")
    processed = 0
    errors = 0
    try:
        top_html = client.fetch_html("top", REF_URLS["top"], force_refresh=force_refresh)
        ms_list = parse_ms_list(top_html)
        if page_ids:
            pid_set = set(page_ids)
            ms_list = [m for m in ms_list if m["page_id"] in pid_set]
        if limit:
            ms_list = ms_list[:limit]

        for entry in ms_list:
            try:
                ms_html = client.fetch_html(
                    f"ms_{entry['page_id']}", entry["url"], force_refresh=force_refresh
                )
                parsed = parse_ms_page(
                    ms_html,
                    page_id=entry["page_id"],
                    url=entry["url"],
                    name=entry["name"],
                )
                if not parsed["levels"]:
                    raise ValueError("No MS levels parsed")
                repo.upsert_ms(parsed)
                processed += 1
            except Exception as exc:
                errors += 1
                repo.record_crawl_error(run_id, entry["url"], type(exc).__name__, str(exc))

        status = "success" if errors == 0 else "partial_error"
        repo.finish_crawl_run(run_id, status, processed, 0, 0, errors)
        return {
            "run_id": run_id,
            "status": status,
            "processed": processed,
            "errors": errors,
        }
    except Exception as exc:
        repo.record_crawl_error(run_id, REF_URLS["top"], type(exc).__name__, str(exc))
        repo.finish_crawl_run(run_id, "failed", processed, 0, 0, errors + 1)
        raise
