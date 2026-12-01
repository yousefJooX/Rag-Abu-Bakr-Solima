"""so  llm  interface we do  it  to make  sure that  we  can  use  any  llm  model  in  the  future  without  changing  the  code  or
not  make a  new class  for  each  llm  model  we  want  to  use.  """

from abc import ABC, abstractmethod
# what is  interface in  python  it  is  a  class  that  defines  a  set  of  methods  that  must  be  implemented  by  any  class  that  inherits  from  it.

class LLMInterface(ABC):

    @abstractmethod  # this fuction  is  abstract  and  must  be  implemented  by  any  class  that  inherits  from  LLMInterface if not work  do error
    def set_generation_model(self, model_id: str):
        """Set the generation model to use for text generation."""
        ...


    @abstractmethod
    def set_embedding_model(self, model_id: str ,embedding_size: int ):
        """Set the embedding model to use for text embeddings."""
        ...

    @abstractmethod
    def generate_text(self, prompt: str ,chat_history: list[dict], max_output_tokens: int = None, temperature: float = None) -> str:
        """Generate text based on the given prompt and return the generated text."""
        ...

    @abstractmethod
    def embed_text(self, text: str , document_type: str = None) -> list[float]:
        """Generate an embedding for the given text and return it as a list of floats."""
        ...
    @abstractmethod
    def construct_prompt(self, prompt: str, role: str) -> str:
        """Construct a prompt for the LLM based on the system and user messages."""
        ...
