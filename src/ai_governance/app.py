from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from ai_governance.platform import GovernancePlatform

LAYER_ORDER = [
    "identity",
    "policy",
    "data",
    "model",
    "guardrails_input",
    "routing",
    "tool_authz",
    "execution",
    "guardrails_output",
    "logged",
]

STATUS_ICON = {"pass": "🟢", "fail": "🔴", "skip": "⚪"}


def get_platform() -> GovernancePlatform:
    if "platform" not in st.session_state:
        st.session_state.platform = GovernancePlatform()
    return st.session_state.platform


def render_lights(layers) -> None:
    by_name = {layer.name: layer for layer in layers}
    cols = st.columns(len(LAYER_ORDER))
    for col, name in zip(cols, LAYER_ORDER, strict=True):
        layer = by_name.get(name)
        status = layer.status if layer else "skip"
        detail = layer.detail if layer else "—"
        col.markdown(f"**{STATUS_ICON.get(status, '⚪')} {name}**")
        col.caption(detail[:80])


def main() -> None:
    st.set_page_config(page_title="AI Governance FDE MVP", page_icon="🛡️", layout="wide")
    platform = get_platform()

    with st.sidebar:
        st.title("AI Governance")
        st.caption("Focused FDE control tower")
        identities = platform.identities()
        labels = {f"{row['display_name']} ({row['role']})": row["subject"] for row in identities}
        choice = st.selectbox("Act as", list(labels.keys()), index=1 if len(labels) > 1 else 0)
        subject = labels[choice]
        current = next(row for row in identities if row["subject"] == subject)
        st.write(f"Role: `{current['role']}`")
        st.write("Status: " + ("active" if current["active"] else f"revoked — {current['revoked_reason']}"))
        st.write(f"Assistant mode: `{platform.assistant_mode}`")
        if st.button("Regenerate demo data"):
            platform.bootstrap(reset=True)
            st.session_state.pop("chat_history", None)
            st.success("Demo data reset.")

    tabs = st.tabs(["Chat", "Model registry", "Kill switch", "Audit log", "Compliance"])

    with tabs[0]:
        st.subheader("Governed assistant")
        st.caption(
            "Every turn runs identity → policy → data → model → guardrails → routing → tool authz → output checks."
        )
        if "chat_history" not in st.session_state:
            st.session_state.chat_history = []
        for turn in st.session_state.chat_history:
            with st.chat_message("user"):
                st.write(turn["question"])
            with st.chat_message("assistant"):
                render_lights(turn["layers"])
                st.write(turn["answer"])
                st.caption(
                    f"allowed={turn['allowed']} · blocked_by={turn['blocked_by']} · "
                    f"route={turn['route']} · mode={turn['mode']}"
                )
                with st.expander("Tool trace"):
                    st.json(turn["trace"])
        prompt = st.chat_input("Ask about an order, refund, product or purge…")
        if prompt:
            result = platform.ask(prompt, subject=subject)
            st.session_state.chat_history.append(
                {
                    "question": prompt,
                    "answer": result.answer,
                    "allowed": result.allowed,
                    "blocked_by": result.blocked_by,
                    "route": result.route,
                    "mode": result.mode,
                    "layers": result.layers,
                    "trace": result.trace,
                }
            )
            st.rerun()

    with tabs[1]:
        st.subheader("Model registry")
        models = platform.registry.list()
        st.dataframe(pd.DataFrame(models), use_container_width=True, hide_index=True)
        with st.form("promote"):
            name = st.selectbox("Model", sorted({m["name"] for m in models}))
            versions = [m["version"] for m in models if m["name"] == name]
            version = st.selectbox("Version", versions)
            stage = st.selectbox("Stage", ["staging", "production", "archived"])
            if st.form_submit_button("Promote / change stage"):
                updated = platform.promote_model(name, version, stage, actor=subject)
                st.success(f"{updated['name']}@{updated['version']} → {updated['stage']}")
                st.rerun()
        st.info(
            f"Live chat uses `ACTIVE_MODEL_NAME={platform.settings.active_model_name}` and only accepts "
            "registry entries in an allowed production stage."
        )

    with tabs[2]:
        st.subheader("Identity kill switch")
        st.dataframe(pd.DataFrame(identities), use_container_width=True, hide_index=True)
        target = st.selectbox("Subject", [row["subject"] for row in identities])
        reason = st.text_input("Revocation reason", value="Suspected misuse")
        cols = st.columns(2)
        if cols[0].button("Revoke access", type="primary"):
            result = platform.kill_switch(target, reason, actor=subject)
            st.warning(result["reason"])
            st.rerun()
        if cols[1].button("Reinstate"):
            result = platform.reinstate(target, actor=subject)
            st.success(result["reason"])
            st.rerun()

    with tabs[3]:
        st.subheader("Audit log")
        status = platform.audit.verify()
        if status.valid:
            st.success(f"Hash chain valid · {status.entries} entries")
        else:
            st.error(f"Hash chain broken at seq={status.first_invalid_seq}")
        entries = platform.audit.entries(100)
        if entries:
            view = []
            for row in entries:
                payload = json.loads(row["payload_json"])
                view.append(
                    {
                        "seq": row["seq"],
                        "ts": row["ts"],
                        "event": row["event"],
                        "actor": row["actor"],
                        "payload": json.dumps(payload)[:120],
                        "entry_hash": row["entry_hash"][:12] + "…",
                    }
                )
            st.dataframe(pd.DataFrame(view), use_container_width=True, hide_index=True)

    with tabs[4]:
        st.subheader("Compliance evidence")
        st.markdown(platform.compliance.render_markdown())
        st.subheader("Data catalog")
        st.dataframe(pd.DataFrame(platform.data.catalog()), use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
