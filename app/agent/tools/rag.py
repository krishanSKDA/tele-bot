import os
from dotenv import load_dotenv

# Document Loaders & Splitters
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Vector Stores & Embeddings
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

# LLM & Core Logic
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool

# Retrieval Chains (Using Classic for v1.x compatibility)
from langchain_classic.chains import create_retrieval_chain
from langchain_classic.chains.combine_documents import create_stuff_documents_chain

load_dotenv()

# Initialize Embeddings
# These will be downloaded to your local cache folder on first run
embeddings = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2"
)

# In-memory store per chat session
vectorstore_cache: dict = {}

def build_vectorstore(file_path: str, chat_id: int):
    """Load a file, chunk it, embed it, and store it in Chroma."""

    # 1. Load based on file type
    if file_path.endswith(".pdf"):
        loader = PyPDFLoader(file_path)
    else:
        loader = TextLoader(file_path, encoding="utf-8")

    docs = loader.load()

    # 2. Chunk the documents
    # 500 characters is a good balance for LLM context windows
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
    )
    chunks = splitter.split_documents(docs)

    # 3. Build/Update vectorstore
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=f"nova_{chat_id}",
    )

    # 4. Cache it per user session
    vectorstore_cache[chat_id] = vectorstore
    return len(chunks)


def answer_from_document(question: str, chat_id: int) -> str:
    """Answer a question using the user's specific uploaded document context."""

    if chat_id not in vectorstore_cache:
        return "⚠️ No document loaded. Please send a PDF or TXT file first."

    vectorstore = vectorstore_cache[chat_id]

    # Initialize Groq LLM
    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        api_key=os.getenv("GROQ_API_KEY"),
        temperature=0, # Keeping it at 0 for factual accuracy
    )

    # Define the Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", "Answer the question using ONLY the context provided. If you don't know, say so.\n\nContext: {context}"),
        ("human", "{input}"),
    ])

    # 5. Create the Chains
    combine_docs_chain = create_stuff_documents_chain(llm, prompt)
    retrieval_chain = create_retrieval_chain(
        vectorstore.as_retriever(search_kwargs={"k": 3}),
        combine_docs_chain
    )

    # 6. Execute RAG
    result = retrieval_chain.invoke({"input": question})
    return f"📄 {result['answer']}"


def clear_document(chat_id: int):
    """Clean up the cache for a specific user."""
    if chat_id in vectorstore_cache:
        del vectorstore_cache[chat_id]