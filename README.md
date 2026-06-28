# MCP Financial Automation

AI-powered business operations automation for SMEs and enterprises.

This repository contains the first production workflow of a broader automation platform designed to automate operational tasks across finance, sales, collections, reporting, and business operations.

The current implementation focuses on financial transaction automation by converting unstructured WhatsApp conversations into structured business records inside Google Sheets.

## Demo Video

Watch the system in action here:

[Demo Video](https://drive.google.com/drive/folders/105Q9rKh7aBOUda3tyjiN3v8ZWJrsp3cK?usp=sharing)

## Engineering Challenges Solved

Building a reliable business automation system required solving several non-trivial challenges:

- **WhatsApp message ingestion and filtering**: Handling raw data feeds and identifying business-relevant groups.
- **Duplicate transaction detection**: Ensuring idempotency and preventing double-logging in ledgers.
- **LLM tool-calling orchestration**: Managing multi-step reasoning and precise JSON schema outputs.
- **Spreadsheet discovery and dynamic sheet selection**: Autonomously finding the correct workspace and tab without hardcoded IDs.
- **Privacy-preserving data pipelines**: Ensuring sensitive user chat data is filtered *before* hitting external LLMs.
- **Permission-restricted tool access**: Limiting LLM capabilities strictly to required Google Sheets actions.
- **Asynchronous Tool Execution**: Managing concurrent and sequential I/O operations across multiple MCP servers using Python's asyncio.
- **Structured extraction from unstructured conversations**: Mapping chaotic chat text into a strict 10-column financial schema.
- **Open-source LLM reliability constraints**: Engineering prompts for `Qwen2.5-7B-Instruct` to guarantee reliable tool invocations.
- **Auditability and transaction traceability**: Maintaining original message context alongside extracted data.

## System Architecture

```mermaid
flowchart TD
    A[WhatsApp Groups] -->|Raw Messages| B(Message Fetcher)
    B -->|Context Filtered| C[(SQLite Deduplication Layer)]
    C -->|Unique Transactions| D{Transaction Extractor<br/>Qwen 7B}
    D -->|Tool Invocation| E[Google Sheets Tool Layer]
    E -->|Structured Insert| F[(Business Ledger)]
```

## Architecture & Data Privacy

This project strictly separates the client logic from the server implementations:

- **Isolated Server Storage**: The live MCP servers (both `whatsapp-mcp` and `google-sheets-mcp`) are kept entirely separate in a dedicated external `server` directory, keeping this workspace strictly for client-side orchestration.
- **Privacy-First Design**: To ensure maximum user privacy and data security, the **WhatsApp server tools are NEVER exposed to the LLM**. Instead, the Python client manually handles the connection, extracts relevant messages (based on specific keywords), and filters the data. Only curated, highly relevant text snippets are forwarded to the LLM. This guarantees that the AI cannot autonomously read or navigate arbitrary private chats.

## How It Works

1. **Group Discovery**: The client manually connects to the WhatsApp MCP server and identifies relevant WhatsApp groups by searching for keywords like `sales`, `payment`, `collection`, `finance`, etc.
2. **Message Extraction & Deduplication**: Recent messages from the identified groups are fetched, parsed, and grouped contextually. The system checks a local **SQLite database** (`processed_msg.db`) to filter out any messages that have already been processed in previous runs.
3. **LLM Processing**: The curated, unique messages are sent to the LLM, which has been granted access *only* to the Google Sheets tools.
4. **Dynamic Data Entry**:
   - The LLM automatically discovers the correct Spreadsheet ID.
   - It identifies the appropriate worksheet/tab dynamically.
   - It senses the spreadsheet data to find the first empty row.
   - It writes a structured 10-column data array (including *Shop Name, Client Name, Location, Transaction ID, Amount, Bank Account Number, GST Number, Payment Status, Date & Time, and Original Message*) directly to the sheet.

## Tech Stack

- **Python 3.11+**
- **LangChain & LangGraph**: For robust agentic workflow orchestration.
- **HuggingFace Hub**: Utilizing `Qwen/Qwen2.5-7B-Instruct` for intelligent parsing and tool execution.
- **Model Context Protocol (MCP)**: For standardized communication with external data sources.
- **SQLite**: For lightweight, persistent local memory to ensure processed messages are never duplicated across client executions.
- **`uv` Package Manager**: For fast and reliable dependency resolution.

## Configuration & Setup

1. **Environment Variables**: Set up your `.env` file with required HuggingFace API tokens and environment variables.
2. **Google Credentials**: The client expects a service account JSON file for Google Sheets access (configured via `GOOGLE_APPLICATION_CREDENTIALS` within the client definition).
3. **Run the Client**:
   Ensure both your WhatsApp and Google Sheets MCP servers are configured in their respective local directories, then simply execute:
   
   ```bash
   uv run python client.py
   ```

## Operational Guardrails

- The LLM is strictly constrained via its prompt to output JSON tool invocations directly, without markdown or conversational filler.
- It dynamically computes row indexes to append data reliably, completely eliminating the risk of overwriting existing ledger records.

## Roadmap & Future Work

- **LangGraph Event-Driven Architecture**: We are actively upgrading this project to fully utilize **LangGraph**. This enhancement will transition the client from a standard procedural script into a highly robust, **event-driven workflow**. By adopting LangGraph, the system will gain continuous listening capabilities, better state management, and improved error handling for fully autonomous, long-running operations.

## Acknowledgments & Server Credits

It is highly recommended (and good open-source practice) to credit the original creators of the underlying tools! 

Additionally, note that **the WhatsApp MCP server was customized** for this project. During development, specific integration challenges arose, which required modifying the original server codebase to tailor it to this client's unique workflow needs.

A huge thank you to the original authors of the underlying servers used in this project:

- **WhatsApp MCP Server**: [lharries/whatsapp-mcp](https://github.com/lharries/whatsapp-mcp)
- **Google Sheets MCP Server**: [xing5/mcp-google-sheets](https://github.com/xing5/mcp-google-sheets)
