# SQL Server MCP Server - Architecture Documentation

## Overview

The SQL Server MCP (Model Context Protocol) Server is a Python-based integration layer that enables GitHub Copilot to interact directly with Microsoft SQL Server databases. This solution bridges the gap between AI-powered development assistance and database operations, allowing developers to query, explore, and manage SQL Server databases through natural language conversations with GitHub Copilot.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        GitHub Copilot                            │
│                     (AI Assistant / Client)                      │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            │ MCP Protocol (stdio)
                            │ JSON-RPC over stdin/stdout
                            │
┌───────────────────────────▼─────────────────────────────────────┐
│                  SQL Server MCP Server                           │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              MCP Server Core                             │   │
│  │         (mcp.server.Server instance)                     │   │
│  │                                                           │   │
│  │  • Tool Registration (@app.list_tools)                   │   │
│  │  • Tool Execution (@app.call_tool)                       │   │
│  │  • Request/Response Handling                             │   │
│  └─────────────────────────┬───────────────────────────────┘   │
│                             │                                    │
│  ┌──────────────────────────▼──────────────────────────────┐   │
│  │              Tool Handlers                               │   │
│  │                                                           │   │
│  │  ┌─────────────────────────────────────────────────┐    │   │
│  │  │  query_sql_server                                │    │   │
│  │  │  Execute arbitrary SQL queries                   │    │   │
│  │  └─────────────────────────────────────────────────┘    │   │
│  │                                                           │   │
│  │  ┌─────────────────────────────────────────────────┐    │   │
│  │  │  list_tables                                     │    │   │
│  │  │  List all database tables                        │    │   │
│  │  └─────────────────────────────────────────────────┘    │   │
│  │                                                           │   │
│  │  ┌─────────────────────────────────────────────────┐    │   │
│  │  │  get_table_schema                                │    │   │
│  │  │  Retrieve table column definitions               │    │   │
│  │  └─────────────────────────────────────────────────┘    │   │
│  └─────────────────────────┬───────────────────────────────┘   │
│                             │                                    │
│  ┌──────────────────────────▼──────────────────────────────┐   │
│  │         Database Connection Layer                        │   │
│  │              (pyodbc)                                     │   │
│  │                                                           │   │
│  │  • Connection Management                                 │   │
│  │  • Query Execution                                       │   │
│  │  • Result Set Formatting                                 │   │
│  │  • Error Handling                                        │   │
│  └─────────────────────────┬───────────────────────────────┘   │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            │ ODBC Connection
                            │ SQL Server Native Protocol
                            │
┌───────────────────────────▼─────────────────────────────────────┐
│                   Microsoft SQL Server                           │
│                                                                   │
│  • Database Engine                                               │
│  • INFORMATION_SCHEMA views                                      │
│  • User Tables & Data                                            │
└─────────────────────────────────────────────────────────────────┘
```

## Component Architecture

### 1. MCP Server Core (`server.py`)

The core component implements the Model Context Protocol server specification. It handles:

- **Server Initialization**: Creates an MCP `Server` instance with the identifier `"sql-server-mcp"`
- **Stdio Transport**: Uses `stdio_server()` for communication via standard input/output streams
- **Asynchronous Operations**: Built on Python's `asyncio` for non-blocking I/O operations

#### Key Functions:

```python
@app.list_tools()  # Registers available tools with the MCP client
@app.call_tool()   # Routes incoming tool execution requests
```

### 2. Tool Registry

Three primary tools are exposed to GitHub Copilot:

#### Tool 1: `query_sql_server`
- **Purpose**: Execute arbitrary SQL queries (primarily SELECT statements)
- **Input**: SQL query string
- **Output**: Formatted table with column headers and row data
- **Use Case**: Ad-hoc data retrieval, custom queries, data analysis

#### Tool 2: `list_tables`
- **Purpose**: Enumerate all tables in the connected database
- **Input**: None (uses current connection context)
- **Output**: List of tables with schema information
- **Implementation**: Queries `INFORMATION_SCHEMA.TABLES`
- **Use Case**: Database exploration, table discovery

#### Tool 3: `get_table_schema`
- **Purpose**: Retrieve column definitions for a specific table
- **Input**: Table name
- **Output**: Column metadata (name, data type, length, nullability, defaults)
- **Implementation**: Queries `INFORMATION_SCHEMA.COLUMNS`
- **Use Case**: Understanding table structure, data modeling, query planning

### 3. Database Connection Layer

Built on `pyodbc`, the industry-standard Python ODBC interface:

#### Connection Management:
- **Connection String**: Loaded from environment variable `SQL_SERVER_CONNECTION_STRING`
- **Connection Pooling**: Each request creates a new connection (stateless design)
- **Timeout Configuration**: 30-second timeout for database operations
- **Resource Cleanup**: Explicit cursor and connection closing after operations

#### Error Handling:
- `pyodbc.Error`: Database-specific errors (syntax, permissions, connectivity)
- Generic `Exception`: Catches unexpected errors and returns user-friendly messages
- Configuration validation: Checks for missing connection string before operations

### 4. Data Flow

1. **Request Initiation**: User asks GitHub Copilot a database-related question
2. **Intent Recognition**: Copilot identifies the need for database interaction
3. **Tool Selection**: MCP client selects appropriate tool (`query_sql_server`, `list_tables`, or `get_table_schema`)
4. **JSON-RPC Call**: Client sends tool invocation request via stdio
5. **Server Processing**: MCP server routes to the appropriate handler function
6. **Database Execution**: Handler opens connection, executes query, fetches results
7. **Response Formatting**: Results are formatted as readable text tables
8. **Response Transmission**: Formatted data is wrapped in `TextContent` and returned to client
9. **User Display**: Copilot presents results in chat interface

## Technology Stack

### Core Dependencies

| Library | Version | Purpose |
|---------|---------|---------|
| `mcp` | ≥0.9.0 | Model Context Protocol implementation |
| `pyodbc` | ≥5.0.0 | ODBC database driver for SQL Server |
| `python-dotenv` | ≥1.0.0 | Environment variable management |

### System Requirements

- **Python**: ≥3.10 (for modern async features and type hints)
- **ODBC Driver**: ODBC Driver 17 or 18 for SQL Server
- **SQL Server**: Compatible with SQL Server 2012+ (uses standard INFORMATION_SCHEMA)

## Configuration

### Environment Variables

```bash
SQL_SERVER_CONNECTION_STRING=DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost;DATABASE=YourDatabase;UID=your_user;PWD=your_password;TrustServerCertificate=yes;
```

### VS Code Integration

The MCP server integrates with GitHub Copilot through VS Code settings:

```json
{
  "github.copilot.chat.mcp.enabled": true,
  "github.copilot.chat.mcp.servers": {
    "sql-server": {
      "command": "python",
      "args": ["-m", "sql_server_mcp.server"],
      "env": {
        "SQL_SERVER_CONNECTION_STRING": "YOUR_CONNECTION_STRING_HERE"
      }
    }
  }
}
```

**How it works:**
1. VS Code launches the Python module when Copilot starts
2. The server listens on stdin for MCP protocol messages
3. Responses are written to stdout
4. VS Code bridges stdio to the Copilot extension

## Security Considerations

### Current Implementation

- **Environment Variables**: Credentials stored in `.env` file (not committed to Git)
- **Connection String Security**: Passed via environment variables, not hardcoded
- **SQL Injection Risk**: No parameterization in `query_sql_server` - relies on trusted input from Copilot
- **Access Control**: Uses SQL Server authentication and permissions

### Recommendations for Production

1. **Parameterized Queries**: Add query sanitization/parameterization
2. **Read-Only Mode**: Consider restricting to SELECT-only operations
3. **Connection Pooling**: Implement connection pooling for performance
4. **Audit Logging**: Log all queries for security auditing
5. **Rate Limiting**: Add request throttling to prevent abuse
6. **Encryption**: Ensure TLS/SSL encryption for database connections

## Extension Points

### Adding New Tools

To add a new tool, follow this pattern:

1. **Register the Tool** in `@app.list_tools()`:
```python
Tool(
    name="new_tool_name",
    description="Clear description for Copilot",
    inputSchema={
        "type": "object",
        "properties": {...},
        "required": [...]
    }
)
```

2. **Implement the Handler** in `@app.call_tool()`:
```python
elif name == "new_tool_name":
    return await new_tool_handler(arguments.get("param"))
```

3. **Create the Handler Function**:
```python
async def new_tool_handler(param: str) -> list[TextContent]:
    # Implementation
    return [TextContent(type="text", text=result)]
```

### Potential Future Enhancements

- **Query History**: Track and cache recent queries
- **Query Builder**: Generate SQL from natural language descriptions
- **Schema Caching**: Cache table schemas for faster responses
- **Multiple Databases**: Support connections to multiple SQL Server instances
- **Stored Procedure Support**: Execute stored procedures with parameters
- **Transaction Support**: Enable multi-statement transactions
- **Export Functionality**: Export query results to CSV/JSON
- **Performance Metrics**: Track query execution times and statistics

## Testing Strategy

### Manual Testing
1. Configure connection string
2. Start VS Code with MCP server configuration
3. Ask Copilot test questions:
   - "List all tables in SQL Server"
   - "Show me the schema for the Users table"
   - "Query the top 10 records from Customers"

### Automated Testing (Future)
- Unit tests for each tool handler
- Mock `pyodbc` connections for isolated testing
- Integration tests with test database
- Error handling tests (invalid queries, connection failures)

## Deployment

### Local Development
```bash
# Install dependencies
pip install -r requirements.txt

# Install package in editable mode
pip install -e .

# Configure environment
cp .env.example .env
# Edit .env with your connection string

# Run server (for testing)
python -m sql_server_mcp.server
```

### Production Deployment
- Package as Python wheel: `python -m build`
- Distribute via PyPI or private package repository
- Configure via environment variables or secret management system
- Monitor via application logging and health checks

## Conclusion

This MCP server demonstrates a clean, extensible architecture for integrating AI assistants with database systems. The modular design separates concerns between protocol handling, tool execution, and database operations, making it easy to maintain, test, and extend with additional functionality.

The use of the Model Context Protocol standard ensures compatibility with multiple AI assistants beyond GitHub Copilot, while the async/await pattern provides efficient handling of concurrent requests.
