from langchain_core.output_parsers import string
from langchain_huggingface import ChatHuggingFace,HuggingFaceEndpoint
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient 
import asyncio
from db import is_msg_exist, save_msg
import sqlite3
import json
import re


load_dotenv()

servers={
    "google-sheets": {
        "transport" :"stdio",
        "command": "uvx",
        "args": [
            "mcp-google-sheets@latest"
        ],
        "env": {
            "GOOGLE_APPLICATION_CREDENTIALS": "C:/Users/gehlo/OneDrive/Desktop/google-sheet-server/mcp-sheet-project-500406-b01ae49d84b7.json"
        }
    },
    "whatsapp": {
        "transport": "stdio",
        "command": "uv",
        "args": [
            "--directory",
            "C:/Users/gehlo/OneDrive/Desktop/whatsapp-mcp/whatsapp-mcp-server",
            "run",
            "python",
            "main.py",
        ]
    }
}


SALES_KEYWORDS = [

    "sales",
    "payment",
    "payments",
    "collection",
    "recovery",
    "finance",
    "accounts",
    "billing"

]

async def initialize_groups(tool_names):
    chats = await tool_names["list_chats"].ainvoke({"limit": 100})
    monitored_groups = {}
    for chat in chats:
        data = json.loads(chat["text"])

        jid = data["jid"]

        group_name = data["name"]

        if not jid.endswith("@g.us"):
            continue

        group_name_lower = group_name.lower()

        # keyword check
        if any(keyword in group_name_lower for keyword in SALES_KEYWORDS):
            monitored_groups[jid] = {"name": group_name}
            print(f"Added: {group_name}")
    
    return monitored_groups

async def get_messages_from_groups(known_groups,tool_names):
    messages={}
    for jid , group in known_groups.items():
        chat_msg = await tool_names["list_messages"].ainvoke({"chat_jid":jid,"limit":20})
        msg = chat_msg[0]["text"]
        messages[jid] = {"group_name" : group["name"] , "messages" : msg }

    return messages

async def split_messages_by_group(messages):
    split_data = {}
    pattern = r'(?=\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\])'

    for jid, group_data in messages.items():
        raw_text = group_data["messages"]
        msg_list = re.split(pattern, raw_text)
        msg_list = [ msg.strip() for msg in msg_list if msg.strip() ]

        split_data[jid] = {
            "group_name": group_data["group_name"],
            "messages": msg_list
        }

    return split_data

async def unique_messages(split_data):
    final_messages ={}
    for jid, group_data in split_data.items():
        msgs = group_data["messages"]
        group_name = group_data["group_name"]
        messages = list(dict.fromkeys(msgs))
        new_messages = []
        for msg in messages:
            if is_msg_exist(msg) == False:
                new_messages.append(msg)

    
        final_messages[jid]={"group_name" : group_name , "messages" : new_messages}
        
    
    return final_messages
                


async def main():
    client = MultiServerMCPClient(servers)
    tools =await client.get_tools()

    tool_names={}
    all_tools=[]
    for tool in tools:
        tool_names[tool.name] = tool
        all_tools.append(tool.name)

    print(all_tools)

    allowed_tool_names = [
        "get_sheet_data","get_sheet_formulas","update_cells","add_rows","add_columns","list_sheets","list_spreadsheets", "search_spreadsheets",
    ]

    allowed_tools = [tool for tool in tools if tool.name in allowed_tool_names ]

    llm = HuggingFaceEndpoint(
        repo_id="Qwen/Qwen2.5-7B-Instruct",
        task="text-generation",
        max_new_tokens=2048,
    )

    llm =ChatHuggingFace(llm=llm)
    llm_with_tools = llm.bind_tools(allowed_tools)
    known_groups={}
    known_groups = await initialize_groups(tool_names)

    msges = await get_messages_from_groups(known_groups,tool_names)

    split_data = await split_messages_by_group(msges)

    final_msgs = await unique_messages(split_data)

    has_new_msg =False
    for group_data in final_msgs.values():
        if group_data["messages"]:
            has_new_msg = True
            break
    
    if has_new_msg == False:
        print("no new messages found")
        return 


    prompt = f""" 
    You are a production-grade, fully autonomous Financial Agent with access to Google Sheets. Your mission is to discover the workspace structure dynamically, pinpoint the exact tab and the first empty row, and accurately dump data without any hardcoded defaults.

    You must follow this absolute execution order sequentially using your context memory:

     --- SEQUENTIAL PROTOCOL ---

        STEP 1: DISCOVER THE SPREADSHEET ID
        - Call 'list_spreadsheets' with an empty object {{}}.
        - Parse the returned list to find the correct `id` matching your project workspace.

        STEP 2: DISCOVER THE SHEET/TAB NAME
        - Do NOT assume the sheet is named "Sheet1".
        - Take the `spreadsheet_id` from Step 1 and call 'list_sheets' with arguments:
        {{"spreadsheet_id": "YOUR_FETCHED_ID"}}
        - Look at the returned array of strings (e.g., ["Sheet1", "Transactions"]). Choose the most relevant sheet name to operate on.

        STEP 3: SENSE THE FIRST EMPTY ROW
        - Take the `spreadsheet_id` and the chosen `sheet` name, then call 'get_sheet_data':
        {{"spreadsheet_id": "YOUR_ID", "sheet": "YOUR_CHOSEN_SHEET"}}
        - Analyze the inner 'values' matrix of the response:
        * Count the total lists inside the 'values' array.
        * If the sheet contains N populated rows, the first free empty row index is: N + 1.
        * If 'values' is empty, start from row 2.

        STEP 4: CALCULATE BOUNDS AND WRITE
        - Count the number of new rows (M) you parsed from the WhatsApp context.
        - Target row K is your empty row index from Step 3. Formulate the precise A1 range string: "A" + K + ":J" + (K + M - 1).
        - Call 'update_cells' to commit the ledger.

        --- CORE TOOL SCHEMAS & CONSTRAINT MAP ---

        1. 'update_cells'
        - Arguments Object Matrix Constraint:
        * "spreadsheet_id": (The exact string id from Step 1)
        * "sheet": (The exact active tab name string discovered in Step 2)
        * "range": (The computed A1 notation string from Step 4, e.g., "A5:J7")
        * "data": A strict 2D list of lists of strings representing transaction attributes.

        Grid Layout Vector inside "data" (Exactly 10 Items):
        [Shop Name, Client Name, Location, Transaction ID, Amount, Bank Account Number, GST Number, Payment Status, Date & Time, Original Message]

        CRITICAL OPERATIONAL GUARDRAILS:
        - Do not add markdown decorations, markdown code fences, or reasoning text summaries in your response block. Your text generation output should remain empty, directly spawning the JSON tool invocation structure.
        - Never substitute the key name 'data' with 'rows' or 'values' inside 'update_cells'.
    Messages: {final_msgs} 

    """

    messages = [HumanMessage(content=prompt)]

    while True:

        response = await llm_with_tools.ainvoke(messages)

        print("\n LLM RESPONSE:")
        print(response)

        if not response.tool_calls:
            print("WORKFLOW COMPLETE")
            break

        messages.append(response)

        for tool_call in response.tool_calls:

            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            print(f"\n EXECUTING TOOL : {tool_name}")
            print(f" ARGS : {tool_args}")

            tool_result = await tool_names[tool_name].ainvoke(tool_args)
            if tool_name == "update_cells" and tool_result:
                for jid, group_data in final_msgs.items():
                    for msg in group_data["messages"]:
                        save_msg(msg)

            print(f" RESULT : {tool_result}")

            messages.append(
                ToolMessage(
                    content=str(tool_result),
                    tool_call_id=tool_call["id"]
                )
            )



if __name__== "__main__" :
    asyncio.run(main())