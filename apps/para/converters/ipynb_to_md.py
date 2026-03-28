import nbformat
from nbconvert import MarkdownExporter
from apps.para.converters.base_converter import BaseConverter

class NotebookToMarkdownConverter(BaseConverter):
    @property
    def source_extension(self) -> str: return ".ipynb"

    @property
    def destination_extension(self) -> str: return ".md"

    def convert(self, source_path: str, destination_path: str) -> bool:
        try:
            with open(source_path, "r", encoding="utf-8") as f:
                nb = nbformat.read(f, as_version=4)

            exporter = MarkdownExporter()
            (body, resources) = exporter.from_notebook_node(nb)

            with open(destination_path, "w", encoding="utf-8") as f:
                f.write(body)
            return True
        except Exception as e:
            print(f"Conversion failed (Notebook to Markdown via nbconvert): {e}")
            return False
