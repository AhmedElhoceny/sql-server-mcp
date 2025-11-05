"""MCP Server for SQL Server integration with GitHub Copilot."""

import asyncio
import pyodbc
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database connection string from environment
CONNECTION_STRING = os.getenv("SQL_SERVER_CONNECTION_STRING")

# Initialize MCP server
app = Server("sql-server-mcp")


@app.list_tools()
async def list_tools() -> list[Tool]:
    """List available tools for the MCP server."""
    return [
        Tool(
            name="query_sql_server",
            description="Execute a SQL query on SQL Server and return results. Use for SELECT statements to retrieve data.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "SQL query to execute (e.g., SELECT * FROM TableName)"
                    }
                },
                "required": ["query"]
            }
        ),
        Tool(
            name="list_tables",
            description="List all tables in the connected SQL Server database",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="get_table_schema",
            description="Get the schema (columns and data types) for a specific table",
            inputSchema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Name of the table to get schema for"
                    }
                },
                "required": ["table_name"]
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Handle tool calls from the MCP client."""
    
    if not CONNECTION_STRING:
        return [TextContent(
            type="text",
            text="Error: SQL_SERVER_CONNECTION_STRING not configured. Please set the environment variable."
        )]
    
    try:
        if name == "query_sql_server":
            return await execute_query(arguments.get("query", ""))
        
        elif name == "list_tables":
            return await list_database_tables()
        
        elif name == "get_table_schema":
            return await get_table_schema(arguments.get("table_name", ""))
        
        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
    
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def execute_query(query: str) -> list[TextContent]:
    """Execute a SQL query and return formatted results."""
    if not query:
        return [TextContent(type="text", text="Error: No query provided")]
    
    try:
        conn = pyodbc.connect(CONNECTION_STRING, timeout=30)
        cursor = conn.cursor()
        cursor.execute(query)
        
        # Fetch results
        rows = cursor.fetchall()
        
        if cursor.description:
            columns = [column[0] for column in cursor.description]
            
            # Format results as a table
            result = f"Query executed successfully. Found {len(rows)} row(s).\n\n"
            result += "Columns: " + " | ".join(columns) + "\n"
            result += "-" * (len(columns) * 20) + "\n"
            
            for row in rows:
                result += " | ".join(str(value) if value is not None else "NULL" for value in row) + "\n"
        else:
            result = f"Query executed successfully. Rows affected: {cursor.rowcount}"
        
        cursor.close()
        conn.close()
        
        return [TextContent(type="text", text=result)]
    
    except pyodbc.Error as e:
        return [TextContent(type="text", text=f"Database Error: {str(e)}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error executing query: {str(e)}")]


async def list_database_tables() -> list[TextContent]:
    """List all tables in the database."""
    query = """
        SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_SCHEMA, TABLE_NAME
    """
    
    try:
        conn = pyodbc.connect(CONNECTION_STRING, timeout=30)
        cursor = conn.cursor()
        cursor.execute(query)
        
        rows = cursor.fetchall()
        
        result = f"Found {len(rows)} table(s) in the database:\n\n"
        result += "Schema | Table Name\n"
        result += "-" * 50 + "\n"
        
        for row in rows:
            result += f"{row[0]} | {row[1]}\n"
        
        cursor.close()
        conn.close()
        
        return [TextContent(type="text", text=result)]
    
    except Exception as e:
        return [TextContent(type="text", text=f"Error listing tables: {str(e)}")]


async def get_table_schema(table_name: str) -> list[TextContent]:
    """Get schema information for a specific table."""
    if not table_name:
        return [TextContent(type="text", text="Error: No table name provided")]
    
    query = """
        SELECT 
            COLUMN_NAME,
            DATA_TYPE,
            CHARACTER_MAXIMUM_LENGTH,
            IS_NULLABLE,
            COLUMN_DEFAULT
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
    """
    
    try:
        conn = pyodbc.connect(CONNECTION_STRING, timeout=30)
        cursor = conn.cursor()
        cursor.execute(query, (table_name,))
        
        rows = cursor.fetchall()
        
        if not rows:
            return [TextContent(type="text", text=f"Table '{table_name}' not found or has no columns")]
        
        result = f"Schema for table '{table_name}':\n\n"
        result += "Column Name | Data Type | Max Length | Nullable | Default\n"
        result += "-" * 80 + "\n"
        
        for row in rows:
            col_name = row[0]
            data_type = row[1]
            max_length = str(row[2]) if row[2] else "N/A"
            nullable = row[3]
            default = row[4] if row[4] else "None"
            
            result += f"{col_name} | {data_type} | {max_length} | {nullable} | {default}\n"
        
        cursor.close()
        conn.close()
        
        return [TextContent(type="text", text=result)]
    
    except Exception as e:
        return [TextContent(type="text", text=f"Error getting table schema: {str(e)}")]


async def main():
    """Main entry point for the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
