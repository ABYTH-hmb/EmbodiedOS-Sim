"""Verify the initial user utterance in Studio after task timing has ended."""
import hashlib
from urllib.parse import quote


def collect(client,conversation,prompt):
    expected=hashlib.sha256(prompt.encode()).hexdigest()
    evidence=dict(conversation=conversation,expected_sha256=expected,verified=False,user_messages=[])
    try:
        page=1
        seen=set()
        received=0
        while True:
            part=client.api("GET","/api/v1/chat/sessions/"+quote(conversation,safe="")+
                            "/messages?page="+str(page)+"&page_size=25")
            messages=part["messages"]
            for message in messages:
                mid=message["id"]
                if mid in seen:
                    raise ValueError("Studio returned a duplicate message across pages")
                seen.add(mid)
                if message.get("role")=="user":
                    evidence["user_messages"].append(dict(id=mid,created_at=message.get("created_at"),
                        sha256=hashlib.sha256(message["content"].encode()).hexdigest()))
            received+=len(messages)
            if received>=part["total"]:
                break
            if not messages:
                raise ValueError("Incomplete Studio message page")
            page+=1
        users=evidence["user_messages"]
        evidence.update(server_message_count=received,followup_user_messages=max(0,len(users)-1),
                        verified=bool(users and users[0]["sha256"]==expected))
    except Exception as exc:
        evidence["read_error"]=type(exc).__name__
    return evidence
