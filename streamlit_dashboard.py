from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass

import streamlit as st


@dataclass
class QueryResult:
    exit_code: int
    elapsed_seconds: float
    output: list[str]


def run_postgres_query(
    sql: str,
    container: str,
    user: str,
    password: str,
    database: str,
    output_sink: list[str],
    output_lock: threading.Lock,
) -> QueryResult:
    cmd = [
        "docker",
        "exec",
        "-i",
        container,
        "psql",
        "-U",
        user,
        "-d",
        database,
        "-qAt",
        "-c",
        sql,
    ]
    env = os.environ.copy()
    env["PGPASSWORD"] = password
    return stream_process(cmd=cmd, output_sink=output_sink, output_lock=output_lock, env=env)


def run_clickhouse_query(
    sql: str,
    container: str,
    user: str,
    password: str,
    database: str,
    output_sink: list[str],
    output_lock: threading.Lock,
) -> QueryResult:
    cmd = [
        "docker",
        "exec",
        "-i",
        container,
        "clickhouse-client",
        "--user",
        user,
        "--password",
        password,
        "--database",
        database,
        "--query",
        sql,
    ]
    return stream_process(cmd=cmd, output_sink=output_sink, output_lock=output_lock)


def stream_process(
    cmd: list[str],
    output_sink: list[str],
    output_lock: threading.Lock,
    env: dict[str, str] | None = None,
) -> QueryResult:
    start = time.perf_counter()
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
    )

    output: list[str] = []
    assert process.stdout is not None
    for line in process.stdout:
        clean_line = line.rstrip("\n")
        output.append(clean_line)
        with output_lock:
            output_sink.append(clean_line)

    exit_code = process.wait()
    elapsed_seconds = time.perf_counter() - start
    return QueryResult(exit_code=exit_code, elapsed_seconds=elapsed_seconds, output=output)


def render_live_output(title: str, lines: list[str], max_lines: int) -> None:
    st.markdown(f"### {title}")
    if not lines:
        st.code("Waiting for output...", language="text")
        return
    st.code("\n".join(lines[-max_lines:]), language="text")


def main() -> None:
    st.set_page_config(page_title="Postgres vs ClickHouse Query Comparator", layout="wide")
    st.title("Postgres vs ClickHouse Query Comparator")
    st.caption("Run the same SQL against both databases and compare access time/output.")

    with st.sidebar:
        st.header("Connection Settings")
        pg_container = st.text_input("Postgres container", value="trades-postgres")
        pg_user = st.text_input("Postgres user", value="postgres")
        pg_password = st.text_input("Postgres password", value="postgres", type="password")
        pg_database = st.text_input("Postgres database", value="trades")

        ch_container = st.text_input("ClickHouse container", value="trades-clickhouse")
        ch_user = st.text_input("ClickHouse user", value="default")
        ch_password = st.text_input("ClickHouse password", value="clickhouse", type="password")
        ch_database = st.text_input("ClickHouse database", value="trades")
        max_output_lines = st.number_input("Visible output lines", min_value=10, max_value=500, value=80, step=10)

    sql = st.text_area(
        "SQL to run on both databases",
        value="SELECT count(*) FROM trades;",
        height=140,
    )

    if st.button("Run on both databases", type="primary"):
        pg_output: list[str] = []
        ch_output: list[str] = []
        pg_lock = threading.Lock()
        ch_lock = threading.Lock()

        left_col, right_col = st.columns(2)
        pg_metrics = left_col.empty()
        ch_metrics = right_col.empty()
        comparison_slot = st.empty()
        pg_output_slot = left_col.empty()
        ch_output_slot = right_col.empty()

        pg_result_box: dict[str, QueryResult | None] = {"value": None}
        ch_result_box: dict[str, QueryResult | None] = {"value": None}

        def run_pg() -> None:
            pg_result_box["value"] = run_postgres_query(
                sql=sql,
                container=pg_container,
                user=pg_user,
                password=pg_password,
                database=pg_database,
                output_sink=pg_output,
                output_lock=pg_lock,
            )

        def run_ch() -> None:
            ch_result_box["value"] = run_clickhouse_query(
                sql=sql,
                container=ch_container,
                user=ch_user,
                password=ch_password,
                database=ch_database,
                output_sink=ch_output,
                output_lock=ch_lock,
            )

        pg_thread = threading.Thread(target=run_pg)
        ch_thread = threading.Thread(target=run_ch)
        pg_thread.start()
        ch_thread.start()

        while pg_thread.is_alive() or ch_thread.is_alive():
            with pg_lock:
                pg_lines = list(pg_output)
            with ch_lock:
                ch_lines = list(ch_output)

            with pg_metrics.container():
                st.metric("Postgres elapsed (s)", "Running...")
            with ch_metrics.container():
                st.metric("ClickHouse elapsed (s)", "Running...")

            with pg_output_slot.container():
                render_live_output("Postgres terminal output", pg_lines, int(max_output_lines))
            with ch_output_slot.container():
                render_live_output("ClickHouse terminal output", ch_lines, int(max_output_lines))

            time.sleep(0.1)

        pg_thread.join()
        ch_thread.join()

        pg_result = pg_result_box["value"]
        ch_result = ch_result_box["value"]
        assert pg_result is not None and ch_result is not None

        with pg_lock:
            pg_lines = list(pg_output)
        with ch_lock:
            ch_lines = list(ch_output)

        with pg_metrics.container():
            st.metric("Postgres elapsed (s)", f"{pg_result.elapsed_seconds:.4f}")
            st.caption(f"Exit code: {pg_result.exit_code}")
        with ch_metrics.container():
            st.metric("ClickHouse elapsed (s)", f"{ch_result.elapsed_seconds:.4f}")
            st.caption(f"Exit code: {ch_result.exit_code}")

        delta = pg_result.elapsed_seconds - ch_result.elapsed_seconds
        slower_elapsed = max(pg_result.elapsed_seconds, ch_result.elapsed_seconds)
        if delta > 0:
            percent_faster = (abs(delta) / slower_elapsed * 100.0) if slower_elapsed > 0 else 0.0
            with comparison_slot.container():
                st.success(
                    f"ClickHouse was faster by {abs(delta):.4f}s ({percent_faster:.2f}% faster than Postgres)."
                )
        elif delta < 0:
            percent_faster = (abs(delta) / slower_elapsed * 100.0) if slower_elapsed > 0 else 0.0
            with comparison_slot.container():
                st.success(
                    f"Postgres was faster by {abs(delta):.4f}s ({percent_faster:.2f}% faster than ClickHouse)."
                )
        else:
            with comparison_slot.container():
                st.info("Both databases completed in the same measured time.")

        with pg_output_slot.container():
            render_live_output("Postgres terminal output", pg_lines, int(max_output_lines))
        with ch_output_slot.container():
            render_live_output("ClickHouse terminal output", ch_lines, int(max_output_lines))

        if pg_result.exit_code != 0 or ch_result.exit_code != 0:
            st.error("At least one query failed. Check terminal output columns for details.")


def is_streamlit_context_available() -> bool:
    return st.runtime.exists()


if __name__ == "__main__":
    if is_streamlit_context_available():
        main()
    else:
        print("Run this dashboard with: uv run streamlit run streamlit_dashboard.py")
