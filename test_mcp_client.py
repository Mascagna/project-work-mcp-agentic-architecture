import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    progetto = Path(__file__).resolve().parent

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_server.py"],
        cwd=str(progetto),
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:

            await session.initialize()

            print("Connessione MCP stabilita!")

            strumenti = await session.list_tools()

            print("\nStrumenti disponibili:")
            for strumento in strumenti.tools:
                print("-", strumento.name)

            print("\nTest giacenza P101:")
            risultato = await session.call_tool(
                "controlla_giacenza",
                {"codice_prodotto": "P101"},
            )

            for contenuto in risultato.content:
                if hasattr(contenuto, "text"):
                    print(contenuto.text)


if __name__ == "__main__":
    asyncio.run(main())