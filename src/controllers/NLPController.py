"""Index project chunks, search their vectors, and answer questions from retrieved text."""

from typing import Any
from unicodedata import name

from models.db_schemes import DataChunk, Project
from stores.llm.LLMinterface import LLMInterface
from stores.llm.provider_errors import ModelProviderError, model_request
from stores.llm.templates.template_parser import TemplateParser
from stores.vectordb.VectorDBInterface import VectorDBInterface


class NLPController:
    """Connect the project index to the configured embedding and generation clients."""

    def __init__(
        self,
        vectordb_client: VectorDBInterface,
        embedding_client: LLMInterface | None,
        *,
        generation_client: LLMInterface | None = None,
        default_language: str = "en",
    ):
        """Store the vector database and model clients used by this controller."""
        self.vectordb_client = vectordb_client
        self.embedding_client = embedding_client
        self.generation_client = generation_client
        self.default_language = default_language

    def create_collection_name(self, project_id: str) -> str:
        """Return the vector collection name for a project."""
        return f"collection_{project_id}"

    def reset_vector_db_collection(self, project: Project) -> bool:
        """Delete the project's vector collection and return whether it was removed."""
        collection_name = self.create_collection_name(project.project_id)
        return self.vectordb_client.delete_collection(collection_name=collection_name)

    def index_into_vector_db(
        self,
        project: Project,
        chunks: list[DataChunk],
        chunks_ids: list[int],
        do_reset: bool = False,
        *,
        collection_name: str | None = None,
    ) -> int:
        """Embed a batch of project chunks and return the number stored in the index."""
        collection_name = collection_name or self.create_collection_name(project.project_id)
        texts = [chunk.chunk_text for chunk in chunks]
        metadata = [chunk.chunk_metadata for chunk in chunks]
        vectors = [self._embed(text, "document") for text in texts]
        if not self.vectordb_client.create_collection(
            collection_name, embedding_size=len(vectors[0]), do_reset=do_reset
        ):
            raise RuntimeError("Could not prepare the vector collection.")

        ids = self.vectordb_client.insert_many(
            collection_name,
            texts=texts,
            vectors=vectors,
            metadata=metadata,
            record_ids=chunks_ids,
        )
        return len(ids)

    def get_vector_db_collection_info(self, project: Project) -> dict[str, Any]:
        """Return the vector collection's settings and statistics."""
        collection_name = self.create_collection_name(project.project_id)
        return self.vectordb_client.get_collection_info(collection_name)

    def search_vector_db_collection(
        self, project: Project, text: str, limit: int
    ) -> list[dict[str, Any]]:
        """Embed a search query and return the closest chunks in the project's index."""
        collection_name = self.create_collection_name(project.project_id)
        vector = self._embed(text, "query")
        return self.vectordb_client.search_by_vector(collection_name, vector, limit)

    def answer_rag_question(
        self, project: Project, question: str, limit: int, *, language: str | None = None
    ) -> tuple[str | None, list[dict[str, Any]]]:
        """Generate an answer and return the source excerpts included in its prompt."""
        generator = self.generation_client
        if generator is None:
            raise RuntimeError("No generation backend is configured.")

        matches = self.search_vector_db_collection(project, question, limit)
        # Prefer the requested locale, then detect Arabic, then use the configured default.
        if language is None and any(
            name(character, "").startswith("ARABIC LETTER ") for character in question
        ):
            language = "ar"
        templates = TemplateParser(language, default_language=self.default_language)
        prompt = templates.get("rag", "question_prompt", {"question": question})
        system_prompt = templates.get("rag", "system_prompt")
        if prompt is None or system_prompt is None:
            raise RuntimeError("The RAG question or system prompt template is missing.")
        sources = []
        for match in matches:
            text = match.get("text")
            if not text or not text.strip():
                continue

            document_prefix = templates.get(
                "rag", "document_prompt", {"doc_num": len(sources) + 1, "chunk_text": ""}
            )
            if document_prefix is None:
                raise RuntimeError("The RAG document prompt template is missing.")
            prefix = f"{prompt}\n\n{document_prefix}"
            excerpt = text.strip()
            candidate = generator.construct_prompt(prefix + excerpt, role="user")["content"]
            # Return only the excerpts that fit within the provider's input limit.
            included_text = candidate[len(prefix):]
            if not included_text:
                break
            sources.append({"id": match["id"], "text": included_text})
            prompt = candidate
            if included_text != excerpt:
                break

        if not sources:
            return None, []

        system_message = generator.construct_prompt(system_prompt, role="system")
        with model_request("generation"):
            answer = generator.generate_text(prompt=prompt, chat_history=[system_message])
        return answer, sources

    def _embed(self, text: str, document_type: str) -> list[float]:
        """Return a document or query vector and reject missing or empty embeddings."""
        if self.embedding_client is None:
            raise RuntimeError("No embedding backend is configured.")
        with model_request("embedding"):
            vector = self.embedding_client.embed_text(text, document_type=document_type)
        if not vector:
            raise ModelProviderError("embedding")
        return vector
