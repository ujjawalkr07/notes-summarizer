import os
import traceback
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from waitress import serve  # Import WSGI server for stability
from gradio_client import Client

# LangChain and LLM imports
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains.summarize import load_summarize_chain
from langchain_core.prompts import PromptTemplate
from langchain_core.documents import Document
from langchain_text_splitters import CharacterTextSplitter

# Language detection
from langdetect import detect, LangDetectException

# --- App and Environment Setup ---
app = Flask(__name__)
CORS(app)
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    raise ValueError("Google API Key not found. Please set GOOGLE_API_KEY in your .env file.")

# --- Global LLM Variable ---
# We initialize this as None. The get_llm() function will handle the connection.
llm_flash = None

def get_llm():
    """
    Retrieves the LLM instance. If the connection was lost or failed,
    it attempts to reconnect. This fixes the 'Service Unavailable' bug.
    """
    global llm_flash
    
    # If the LLM is already connected and working, return it
    if llm_flash:
        return llm_flash
    
    # Otherwise, try to connect (Lazy Initialization / Reconnection)
    try:
        print("🔄 Connecting to Gemini 2.5 Flash...")
        # Using a timeout of 120s to be safe
        new_llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=api_key, timeout=120)
        
        # Optional: You could run a tiny test invoke here to verify, but it costs time/tokens.
        # For speed, we will assume initialization worked if no error was raised.
        
        print("✅ Gemini Connected Successfully!")
        llm_flash = new_llm
        return llm_flash
    except Exception as e:
        print(f"❌ Connection Failed: {e}")
        return None


# --- Language Detection Helper ---
def detect_input_language(text):
    """Detects the language of the input text, defaults to English if detection fails."""
    try:
        return detect(text).capitalize()
    except LangDetectException:
        return "English"


# --- Summarization Function ---
def get_text_summary(text):
    """Summarizes a given text using a LangChain summarization chain."""
    
    # 1. Get the Active LLM (with retry logic)
    active_llm = get_llm()
    
    if not active_llm:
        return "ERROR: Summarization service unavailable. Could not connect to Gemini."
    
    target_language = detect_input_language(text)
    
    prompt_template = f"""Write a concise summary of the following text in {target_language}.
    Text: "{{text}}"
    CONCISE SUMMARY in {target_language}:"""
    
    PROMPT = PromptTemplate(template=prompt_template, input_variables=["text"])
    
    docs = [Document(page_content=text)]
    
    try:
        if len(text.split()) > 1000:
            text_splitter = CharacterTextSplitter(chunk_size=4000, chunk_overlap=100) 
            split_docs = text_splitter.split_documents(docs)
            chain = load_summarize_chain(active_llm, chain_type="map_reduce")
            summary = chain.run(split_docs)
        else:
            chain = load_summarize_chain(active_llm, chain_type="stuff", prompt=PROMPT)
            summary = chain.run(docs)
        return summary
        
    except Exception as e:
        # If an error occurs (like Rate Limit), reset the LLM variable so we try fresh next time
        print(f"Error during summarization: {e}")
        global llm_flash
        llm_flash = None 
        raise e # Re-raise to be caught by the API endpoint


# --- Auto-correction/Completion Function ---
def get_autocorrect_and_complete(text):
    """Uses the CLOUD LLM (Gemini Flash) for fast multilingual correction."""
    
    if not text.strip():
        return ""

    # 1. Get the Active LLM (with retry logic)
    active_llm = get_llm()
    
    if not active_llm:
        return "ERROR: Correction service unavailable. Could not connect to Gemini."

    prompt = PromptTemplate(
        input_variables=["input_text"],
        template="""You are a multilingual text assistant. Given the following text,
        correct typos, complete partial words, and ensure the output is in the same language as the input.
        Provide only the final corrected or completed text, with no extra explanations.
        
        Text: "{input_text}"
        Corrected and Completed Text:
        """
    )
    llm_chain = prompt | active_llm
    
    try:
        result = llm_chain.invoke({"input_text": text})
        return result.content if hasattr(result, 'content') else str(result)
    except Exception as e:
        # If an error occurs (like Rate Limit), reset the LLM variable
        print(f"Error during correction: {e}")
        global llm_flash
        llm_flash = None
        return "ERROR: Could not generate correction (Rate Limit or Network Error)."


# --- API Endpoints ---
@app.route('/api/summarize', methods=['POST'])
def summarize():
    data = request.json
    text = data.get('text', '')
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    try:
        summary = get_text_summary(text)
        if summary.startswith("ERROR"):
             return jsonify({"error": summary}), 503
        return jsonify({"summary": summary})
    except Exception as e:
        traceback.print_exc()
        print(f"Summarization Error: {e}")
        return jsonify({"error": "Internal Summarization Error. Check backend terminal."}), 500

@app.route('/api/correct', methods=['POST'])
def correct_text():
    data = request.json
    text = data.get('text', '')
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    try:
        corrected_text = get_autocorrect_and_complete(text)
        if corrected_text.startswith("ERROR"):
            return jsonify({"error": corrected_text}), 503
        return jsonify({"corrected_text": corrected_text})
    except Exception as e:
        traceback.print_exc()
        print(f"Correction Error: {e}")
        return jsonify({"error": "Internal Correction Error. Check backend terminal."}), 500
    
@app.route('/api/extractive', methods=['POST'])
def extractive_summary():
    data = request.json
    text = data.get('text', '')
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    try:
        # Calls the external Gradio Live API
        client = Client("https://2d6cf134e3816ebedb.gradio.live/")
        result = client.predict(
            text=text,
            api_name="/predict"
        )
        return jsonify({"summary": result})
    except Exception as e:
        traceback.print_exc()
        print(f"Extractive Summarization Error: {e}")
        return jsonify({"error": "Internal Extractive Summarization Error. Check backend terminal."}), 500

if __name__ == '__main__':
    print("Starting production-grade server with Waitress on http://0.0.0.0:5000...")
    serve(app, host='0.0.0.0', port=5000)