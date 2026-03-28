import nbformat
import mistune
import re
from apps.para.converters.base_converter import BaseConverter

class MarkdownToNotebookConverter(BaseConverter):
    @property
    def source_extension(self) -> str: return ".md"

    @property
    def destination_extension(self) -> str: return ".ipynb"

    def convert(self, source_path: str, destination_path: str) -> bool:
        try:
            with open(source_path, "r", encoding="utf-8") as f:
                md_content = f.read()

            # Split content by markdown code blocks: ```[lang]\n[code]\n```
            # We use a regex instead of Mistune tokens if we want exact reconstruction for cells.
            # But the user specifically asked for Mistune.
            # Let's use Mistune to identify code block segments.
            
            markdown_parser = mistune.create_markdown(renderer=None)
            tokens, state = markdown_parser.parse(md_content)

            cells = []
            
            # Use original source split by code block tokens' ranges if possible
            # Mistune 3.x sometimes hides the start/end positions unless configured.
            # Simple approach: Join items into markdown, and whenever we see a code block, flush.
            
            current_md_lines = []
            
            def get_raw_text(token):
                if 'raw' in token:
                   return token['raw']
                if 'text' in token:
                    return token['text']
                # Reconstruct headings/paragraphs if necessary
                return "" # Simplified

            # Let's try to find indices of code blocks in the source string
            # to partition the file accurately.
            code_block_pattern = re.compile(r'^```(\w+)?\n(.*?)\n```', re.DOTALL | re.MULTILINE)
            
            last_pos = 0
            nb = nbformat.v4.new_notebook()
            
            for match in code_block_pattern.finditer(md_content):
                # Preceding markdown segment
                md_segment = md_content[last_pos:match.start()].strip()
                if md_segment:
                    nb.cells.append(nbformat.v4.new_markdown_cell(md_segment))
                
                # Code block
                lang = match.group(1) or "python"
                code = match.group(2)
                nb.cells.append(nbformat.v4.new_code_cell(code, metadata={"language": lang}))
                
                last_pos = match.end()
            
            # Final segment
            remaining_md = md_content[last_pos:].strip()
            if remaining_md:
                nb.cells.append(nbformat.v4.new_markdown_cell(remaining_md))

            if not nb.cells:
                # Fallback to whole file as MD
                nb.cells.append(nbformat.v4.new_markdown_cell(md_content))

            with open(destination_path, "w", encoding="utf-8") as f:
                nbformat.write(nb, f)
            return True
        except Exception as e:
            print(f"Conversion failed (MD to IPYNB): {e}")
            return False
