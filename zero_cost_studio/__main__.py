"""Entry point Zero-Cost Studio MCP.

Default: transport stdio (stdlib, kompatibilitas lokal/G6).
Mode jaringan native (split RusaAi lokal + Studio di VPS):
    python -m zero_cost_studio --transport streamable-http
Host/port/token dari --host/--port atau environment STUDIO_MCP_HOST,
STUDIO_MCP_PORT, STUDIO_MCP_AUTH_TOKEN. Bind non-loopback tanpa token
ditolak (fail-closed). Di VPS wajib TLS/tunnel di depan endpoint ini.
"""
import argparse
import sys

from .server import serve


def main(argv=None):
    parser = argparse.ArgumentParser(prog="zero_cost_studio")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"],
                        default="stdio")
    parser.add_argument("--host", default=None,
                        help="host bind mode jaringan (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None,
                        help="port mode jaringan (default 8101)")
    args = parser.parse_args(argv)
    if args.transport == "stdio":
        serve()
        return 0
    from .network import serve_network

    try:
        serve_network(host=args.host, port=args.port)
    except (ValueError, RuntimeError) as exc:
        print(f"zero-cost-studio: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
