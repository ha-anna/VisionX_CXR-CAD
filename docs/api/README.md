# VisionX API
[English](README.md) | [한국어](README.ko.md)
VisionX is an academic chest X-ray analysis prototype. FastAPI serves multi-label predictions and finding-specific Grad-CAM to a separate Streamlit viewer. Outputs are not clinical diagnoses; do not submit identifiable patient images.

![System architecture](assets/architecture.svg)

## Documentation

| Guide | Contents |
|---|---|
| [Architecture](architecture.md) | Runtime and request lifecycle |
| [Endpoints](endpoints.md) | HTTP contracts and errors |
| [Model management](model-management.md) | Artifacts and inference |
| [Configuration](configuration.md) | Settings and secrets |
| [Deployment](deployment.md) | Production CI/CD |
| [Security](security.md) | Controls and limitations |
| [Testing](testing.md) | Checks and historical results |
| [Operations](operations.md) | Monitoring and recovery |

## Quick check

Set `API_URL` to your environment's base URL (without trailing slash), then run:

```bash
export API_URL=https://api.example.com
curl --fail "${API_URL}/health"
```

Interactive API reference: `${API_URL}/docs`; OpenAPI: `${API_URL}/openapi.json`.

See [configuration](configuration.md) for command prerequisites. Diagrams are standalone SVGs. The DOT files preserve their logical graphs; [render_diagrams.py](assets/render_diagrams.py) defines the redesigned SVG layouts. Regenerating with Graphviz will not reproduce that design.

To rebuild the designed SVGs from the repository root:

```bash
python3 docs/api/assets/render_diagrams.py
```

When changing a diagram’s technical content, update the DOT graph and the Python layout definitions together. See also the [dashboard guides](../dashboard/README.md) and [deployment overview](../deployment.md).
