"""文本切分器 - 按段落与长度切分 Markdown/纯文本."""



import hashlib  # 导入哈希模块，用于生成块 ID

import re  # 导入正则表达式

from pathlib import Path  # 导入路径处理



from app.config import settings  # 导入全局配置

from app.infra.rag.document import DocumentChunk  # 导入文档块类型





# 通用文本切分器：段落优先，超长段落再按窗口切分

class TextChunker:

    """通用文本切分器：段落优先，超长段落再按窗口切分."""



    # 初始化切分窗口与重叠长度

    def __init__(self, chunk_size: int | None = None, chunk_overlap: int | None = None) -> None:

        self.chunk_size = chunk_size or settings.rag_chunk_size  # 单块最大字符数

        self.chunk_overlap = chunk_overlap or settings.rag_chunk_overlap  # 相邻块重叠字符数



    # 将整篇文本切分为 DocumentChunk 列表

    def chunk(self, text: str, *, source: str) -> list[DocumentChunk]:

        paragraphs = self._split_paragraphs(text)  # 先按空行拆段

        chunks: list[DocumentChunk] = []  # 输出块列表

        buffer = ""  # 当前累积缓冲区

        for para in paragraphs:  # 遍历段落

            candidate = f"{buffer}\n\n{para}".strip() if buffer else para  # 尝试与缓冲区合并

            if len(candidate) <= self.chunk_size:  # 未超长则继续累积

                buffer = candidate

                continue

            if buffer:  # 缓冲区已有内容且合并后超长，先刷出缓冲区

                chunks.extend(self._flush_buffer(buffer, source=source, start_index=len(chunks)))

                buffer = ""

            if len(para) <= self.chunk_size:  # 单段未超长直接成块

                chunks.append(self._make_chunk(para, source=source, index=len(chunks)))

                continue

            chunks.extend(self._window_split(para, source=source, start_index=len(chunks)))  # 超长段滑窗切分



        if buffer:  # 收尾剩余缓冲区

            chunks.extend(self._flush_buffer(buffer, source=source, start_index=len(chunks)))



        return chunks  # 返回全部块



    # 从文件路径读取并切分

    def chunk_file(self, path: Path) -> list[DocumentChunk]:

        text = path.read_text(encoding="utf-8")  # 读取 UTF-8 文本

        return self.chunk(text, source=str(path))  # 按路径作为来源切分



    # 按空行拆段并去掉 Markdown 标题符号前缀

    @staticmethod

    def _split_paragraphs(text: str) -> list[str]:

        parts = re.split(r"\n\s*\n", text.strip())  # 双换行分段

        cleaned: list[str] = []  # 清洗后的段落

        for part in parts:  # 遍历原始段

            line = part.strip()  # 去首尾空白

            if not line:  # 跳过空段

                continue

            cleaned.append(re.sub(r"^#+\s*", "", line, flags=re.MULTILINE))  # 去掉行首 # 标题

        return cleaned  # 返回段落列表



    # 将缓冲区内容刷为一个或多个块

    def _flush_buffer(self, buffer: str, *, source: str, start_index: int) -> list[DocumentChunk]:

        if len(buffer) <= self.chunk_size:  # 未超长单块输出

            return [self._make_chunk(buffer, source=source, index=start_index)]

        return self._window_split(buffer, source=source, start_index=start_index)  # 超长则滑窗



    # 滑窗切分超长文本

    def _window_split(self, text: str, *, source: str, start_index: int) -> list[DocumentChunk]:

        chunks: list[DocumentChunk] = []  # 输出列表

        step = max(1, self.chunk_size - self.chunk_overlap)  # 步长至少为 1

        for offset in range(0, len(text), step):  # 按步长滑动

            piece = text[offset : offset + self.chunk_size].strip()  # 截取窗口

            if not piece:  # 空窗跳过

                continue

            chunks.append(self._make_chunk(piece, source=source, index=start_index + len(chunks)))  # 追加块

            if offset + self.chunk_size >= len(text):  # 已到末尾

                break

        return chunks  # 返回滑窗块



    # 构造带稳定 ID 的 DocumentChunk

    @staticmethod

    def _make_chunk(text: str, *, source: str, index: int) -> DocumentChunk:

        digest = hashlib.md5(f"{source}:{index}:{text[:64]}".encode("utf-8")).hexdigest()[:12]  # 摘要前缀

        chunk_id = f"{Path(source).stem}-{index}-{digest}"  # 组合块 ID

        return DocumentChunk(  # 返回文档块

            id=chunk_id,

            text=text,

            source=source,

            metadata={"index": index},

        )
