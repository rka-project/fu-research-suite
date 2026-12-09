"""Run with the Python interpreter of an installed RKA Core 3.1 environment.

Starts three fresh, deterministic worker processes against a throwaway database.
MCP calls use the real installed server, HTTP routes and SQLite. Only transport
is redirected to an in-process ASGI app; no network connections are allowed.
"""
import asyncio
from contextlib import ExitStack
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from unittest.mock import patch

import httpx
from mcp import Client
import rka
from rka.api.app import create_app
from rka.config import RKAConfig
from rka.mcp import server
from rka.mcp.operations_schema import OPERATIONS_SCHEMA


def no_network(event, _args):
    if event == "socket.connect":
        raise RuntimeError("network disabled for this integration test")


async def call(tool, op, pid, *, expect_error=False, **fields):
    async with Client(server.mcp, mode="legacy") as client:
        response = await client.call_tool(tool, {"args": {"operation": op, "project_id": pid, **fields}})
    text = "\n".join(block.text for block in response.content if block.type == "text")
    assert bool(response.is_error) == expect_error, (op, text)
    return text


async def read(op, pid, **fields):
    return await call("rka_query", op, pid, **fields)


async def write(op, pid, **fields):
    return await call("rka_execute", op, pid, **fields)


async def example(op, pid, which=0, **overrides):
    values = dict(OPERATIONS_SCHEMA[op]["examples"][which]["call"], **overrides)
    del values["operation"], values["project_id"]
    return json.loads(await write(op, pid, **values))


def entity_id(result, prefix):
    return re.search(r"\b" + prefix + r"_[A-Z0-9]+\b", result).group()


async def create(pid, client):
    note = await write("record_note", pid, source="brain", type="note", content="Synthetic pilot comparison")
    nid = entity_id(note, "jrn")
    decision = await write("record_decision", pid, question="What uncertainty must future readers see?",
                           chosen="Keep the confidence interval", rationale="It spans zero",
                           phase="analysis", decided_by="brain", kind="design_choice", related_journal=[nid])
    did = entity_id(decision, "dec")
    async with client(pid) as api:
        response = await api.post("/api/claims", json={"source_entry_id": nid, "claim_type": "result",
                                                      "content": "The synthetic interval spans zero."})
        response.raise_for_status()
        cid = response.json()["id"]
    xp = await example("create_experiment", pid)
    run = await example("create_experiment_run", pid, experiment_id=xp["id"])
    await example("transition_experiment_run", pid, id=run["id"], expected_revision=run["revision"])
    obs = await example("record_experiment_observation", pid, run_id=run["id"])
    loc = await example("add_evidence_locator", pid, observation_id=obs["id"])
    ic = await example("create_interpretation_candidate", pid, 1, source_id=obs["id"])
    ic = json.loads(await write("triage_interpretation_candidate", pid, id=ic["id"], action="start_review",
                                expected_revision=ic["revision"], actor="brain", reason="Inspect pilot comparison."))
    await example("triage_interpretation_candidate", pid, 1, id=ic["id"], expected_revision=ic["revision"],
                  target_entity_id=cid)
    card = dict(target="§2 / comparison", file_revision="fixture-r3", objective="Check support before writing",
                claim=cid, observation=obs["id"], locator=loc["id"], return_to="Coordinator",
                deliverable="scoped verdict and unresolved evidence; local patch stays local")
    fields = dict(type="note", source="brain", content=json.dumps(card), tags=["review-handoff"],
                  request_id="handoff-fixture-r3", provenance={"related_decisions": [did]})
    hid = entity_id(await write("record_note", pid, **fields), "jrn")
    assert entity_id(await write("record_note", pid, **fields), "jrn") == hid
    receipt = json.loads(await read("note_write_receipt", pid, request_id=fields["request_id"]))
    assert hid in json.dumps(receipt)
    return {"project_id": pid, "handoff_id": hid, "file_revision": card["file_revision"]}


async def pickup(ticket):
    pid, hid = ticket["project_id"], ticket["handoff_id"]
    current = json.loads(await read("entity", pid, id=hid))
    card = json.loads(current["content"])
    assert card["file_revision"] == ticket["file_revision"]
    did, = current["related_decisions"]
    decision = json.loads(await read("entity", pid, id=did))
    assert decision["chosen"] == "Keep the confidence interval"
    pack = json.loads(await read("claim_verification_pack", pid, claim_ids=[card["claim"]]))
    entry, = pack["claims"]
    evidence, = entry["evidence"]
    assert not pack["not_found"] and not pack["truncated"]
    assert evidence["observation"]["id"] == card["observation"] and evidence["role"] == "qualifier"
    assert evidence["locators"][0]["id"] == card["locator"]
    assert evidence["observation"]["direction"] == "inconclusive"
    direct = json.loads(await read("experiment_observations", pid, id=card["observation"]))
    assert direct["id"] == card["observation"]
    return pid, hid, card, did


async def blind_pickup(ticket):
    """Fetch only the stripped blind checker packet — never read related_decisions or prior judgments."""
    pid, hid = ticket["project_id"], ticket["handoff_id"]
    current = json.loads(await read("entity", pid, id=hid))
    raw_card = json.loads(current["content"])
    for withheld in ("approved_meaning", "chosen", "rationale", "author_verdict"):
        assert withheld not in raw_card, f"prior judgment leaked into blind packet: {withheld}"
    assert raw_card["file_revision"] == ticket["file_revision"]
    pack = json.loads(await read("claim_verification_pack", pid, claim_ids=[raw_card["claim"]]))
    entry, = pack["claims"]
    evidence, = entry["evidence"]
    assert not pack["not_found"] and not pack["truncated"]
    assert evidence["observation"]["id"] == raw_card["observation"] and evidence["role"] == "qualifier"
    assert evidence["locators"][0]["id"] == raw_card["locator"]
    assert evidence["observation"]["direction"] == "inconclusive"
    direct = json.loads(await read("experiment_observations", pid, id=raw_card["observation"]))
    assert direct["id"] == raw_card["observation"]
    return pid, hid, raw_card


async def reviewer(ticket):
    pid, hid, card = await blind_pickup(ticket)
    assert card["return_to"] == "Coordinator" and "scoped verdict" in card["deliverable"]
    result = {"reply_to": hid, "target": card["target"], "file_revision": card["file_revision"],
              "claim": card["claim"], "observation": card["observation"],
              "verdict": "inconclusive; no directional advantage is justified",
              "local_receipt": "authoring-ir/reviews/fixture-r3.json"}
    fields = dict(type="log", source="executor", request_id="review-fixture-r3", content=json.dumps(result),
                  tags=["review-result", "handoff-" + hid])
    rid = entity_id(await write("record_note", pid, **fields), "jrn")
    assert entity_id(await write("record_note", pid, **fields), "jrn") == rid
    return {"result_id": rid, "blind_packet_isolated": True}


async def coordinator(ticket):
    pid, hid, card, did = await pickup(ticket)
    listing = await read("journal", pid, filters={"tags": ["review-result", "handoff-" + hid]})
    rid = entity_id(listing, "jrn")
    reply = json.loads((json.loads(await read("entity", pid, id=rid)))["content"])
    assert reply["reply_to"] == hid and reply["file_revision"] == card["file_revision"]
    assert reply["observation"] == card["observation"] and reply["claim"] == card["claim"]
    fields = dict(type="log", source="brain", request_id="disposition-fixture-r3",
                  tags=["review-disposition","handoff-" + hid], provenance={"related_decisions":[did]},
                  content=json.dumps({"reply_to":rid,"handoff":hid,"file_revision":card["file_revision"],
                                      "disposition":"Retain uncertainty; no claim status or mission transition."}))
    disposition_id = entity_id(await write("record_note", pid, **fields),"jrn")
    assert disposition_id in await read("journal", pid, filters={"tags":["review-disposition","handoff-"+hid]})
    assert (json.loads(await read("entity",pid,id=hid)))["status"] == "active"
    return {"handoff":hid,"resolved_return":rid,"disposition":disposition_id}


async def formal_control(ticket):
    pid, hid, card, did = await pickup(ticket)
    mis = entity_id(await write("create_mission",pid,objective="Check the frozen tables.",
                                phase="test",motivated_by_decision=did), "mis")
    progress = await write("record_note",pid,source="executor",type="log",content="Partial progress on fixture.",
                           provenance={"related_mission":mis},request_id="formal-progress")
    open_mission = json.loads(await read("mission",pid,id=mis))
    assert open_mission["status"] != "complete" and not open_mission["report"]
    report = dict(mission_id=mis,summary="Checked frozen synthetic evidence.",observation_ids=[card["observation"]])
    await write("submit_report",pid,**report)
    await write("submit_report",pid,**report)
    closed = json.loads(await read("mission",pid,id=mis))
    assert closed["status"]=="complete"
    dispute = await call("rka_execute","submit_report",pid,expect_error=True,
                         mission_id=mis,summary="Changed result after closure.")
    assert "cannot be overwritten" in dispute
    return {"mission":mis,"before_report":open_mission["status"],"after_report":closed["status"],
            "identical_retry":"accepted","different_retry":"rejected","progress":entity_id(progress,"jrn")}



async def run_worker(phase, folder, ticket):
    cfg = RKAConfig(project_dir=folder, data_dir=folder, db_path=folder/"test.db",
                    llm_enabled=False, embeddings_enabled=False)
    app = create_app(cfg)
    async with app.router.lifespan_context(app):
        transport=httpx.ASGITransport(app=app)
        def client(project_id=None):
            headers={"X-RKA-Actor": "executor" if phase=="review" else "brain"}
            if project_id: headers["X-RKA-Project"]=project_id
            return httpx.AsyncClient(transport=transport,base_url="http://fixture.invalid",headers=headers)
        # RKA's handlers import shared _client by name. Patch every installed binding.
        factory=server._client
        with ExitStack() as stack:
            for name,module in list(sys.modules.items()):
                if name.startswith("rka.mcp.") and getattr(module,"_client",None) is factory:
                    stack.enter_context(patch.object(module,"_client",client))
            if phase=="create":
                async with client() as c:
                    resp=await c.post("/api/projects",json={"name":"Sparse handoff fixture"})
                    resp.raise_for_status()
                return await create(resp.json()["id"],client)
            if phase=="review": return await reviewer(ticket)
            if phase=="resolve": return await coordinator(ticket)
            return await formal_control(ticket)


def launch(phase, folder, ticket):
    p=subprocess.run([sys.executable,"-B",__file__,phase,str(folder)],input=json.dumps(ticket),text=True,
                     stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
    if p.returncode: raise RuntimeError(p.stderr[-4500:])
    return json.loads(p.stdout.strip().splitlines()[-1])


if __name__=="__main__":
    sys.addaudithook(no_network)
    if len(sys.argv)>1:
        print(json.dumps(asyncio.run(run_worker(sys.argv[1],Path(sys.argv[2]),json.load(sys.stdin)))))
    else:
        with tempfile.TemporaryDirectory(prefix="fu-sparse-") as temp:
            folder=Path(temp)
            ticket=launch("create",folder,{})
            returned=launch("review",folder,ticket)
            resolved=launch("resolve",folder,ticket)
            assert returned["result_id"] == resolved["resolved_return"]
            formal=launch("formal",folder,ticket)
            assert formal["after_report"]=="complete"
        print(json.dumps({"rka_version": rka.__version__, "database": "disposable, deleted",
                          "network": "disabled",
                          "contract_rehearsal": "deterministic 3-process RKA ASGI lifecycle (not independent LLM agents)",
                          "blind_packet_isolated": returned["blind_packet_isolated"],
                          "ticket_keys": list(ticket), "verified": resolved,
                          "separate_formal_control": formal}, indent=2))
