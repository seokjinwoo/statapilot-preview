import asyncio, json, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    request = json.load(sys.stdin)
    params = StdioServerParameters(command=sys.executable, args=['-I', '-m', 'stata_mcp'], env=request['env'])
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        result = await client.call_tool('stata_run', {'code': request['code']})
        data = result.structuredContent or {}
        if result.isError or not data.get('ok'):
            raise RuntimeError('Stata MCP failed')
        print(json.dumps(data))


if __name__ == '__main__':
    asyncio.run(main())
