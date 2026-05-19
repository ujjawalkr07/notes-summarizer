import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './App.css';

const API_URL = 'http://localhost:5000/api'; 

function App() {
  const [activeMode, setActiveMode] = useState('abstractive');
  const [inputText, setInputText] = useState('');
  const [summary, setSummary] = useState('');
  const [correctedText, setCorrectedText] = useState('');
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [loadingCorrection, setLoadingCorrection] = useState(false);
  const [showSummary, setShowSummary] = useState(false); 
  const [error, setError] = useState(null);

  useEffect(() => {
    if (inputText.length < 5) {
      setCorrectedText('');
      return;
    }
    setLoadingCorrection(true);
    const timer = setTimeout(() => {
      axios.post(`${API_URL}/correct`, { text: inputText })
        .then(response => {
          setCorrectedText(response.data.corrected_text);
          setLoadingCorrection(false);
        })
        .catch(() => setLoadingCorrection(false));
    }, 1000); 
    return () => clearTimeout(timer);
  }, [inputText]);

  const handleSummarize = async () => {
    if (!inputText.trim()) return;
    setLoadingSummary(true);
    setError(null);
    try {
      const endpoint = activeMode === 'abstractive' ? '/summarize' : '/extractive';
      const response = await axios.post(`${API_URL}${endpoint}`, { text: inputText });
      setSummary(response.data.summary);
      setShowSummary(true); 
    } catch (err) {
      setError(`${activeMode === 'abstractive' ? 'Abstractive' : 'Extractive'} summary service unavailable.`);
    } finally {
      setLoadingSummary(false);
    }
  };

  // NEW: Helper function to switch modes and clear all cells
  const handleModeSwitch = (mode) => {
    setActiveMode(mode);
    setInputText('');        // Clears the input text area
    setSummary('');          // Clears the generated summary
    setCorrectedText('');    // Clears live suggestions
    setShowSummary(false);   // Hides the summary drawer
    setError(null);          // Clears any errors
  };

  return (
    <div className={`app-container ${activeMode}-theme`}>
      <header className="app-header">
        <h1>Note Summarizer <span className="ai-badge">AI</span></h1>
        
        <div className="mode-toggle">
          <button 
            className={`toggle-btn ${activeMode === 'abstractive' ? 'active' : ''}`}
            onClick={() => handleModeSwitch('abstractive')}
          >
            Abstractive
          </button>
          <button 
            className={`toggle-btn ${activeMode === 'extractive' ? 'active' : ''}`}
            onClick={() => handleModeSwitch('extractive')}
          >
            Extractive
          </button>
        </div>
      </header>

      <main className="main-workspace">
        <div className="card input-card">
          <div className="card-header">
            <h3>Original Text</h3>
            <span className="status">Editor</span>
          </div>
          <textarea
            className="text-input"
            placeholder="Type your notes here..."
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
          />
          <div className="button-group">
            <button
              className="summarize-button"
              onClick={handleSummarize}
              disabled={loadingSummary || !inputText.trim()}
            >
              {loadingSummary ? 'Thinking...' : `Generate ${activeMode === 'abstractive' ? 'Abstractive' : 'Extractive'} Summary`}
            </button>
            {summary && !loadingSummary && (
              <button className="view-button" onClick={() => setShowSummary(true)}>
                View Summary ↑
              </button>
            )}
          </div>
        </div>

        <div className="card suggestion-card">
          <div className="card-header">
            <h3>Live Suggestion</h3>
            {loadingCorrection && <div className="spinner-small"></div>}
          </div>
          <div className="display-area">
            {correctedText ? <p className="fade-in">{correctedText}</p> : <p className="placeholder-text">Corrections appear here...</p>}
          </div>
        </div>
      </main>

      <div className={`summary-drawer ${showSummary ? 'drawer-open' : ''}`}>
        <div className="drawer-handle" onClick={() => setShowSummary(false)}>
           ▼ Hide Summary & Edit
        </div>
        <div className="card full-summary-card">
          <div className="card-header">
            <h3>{activeMode === 'abstractive' ? 'Abstractive' : 'Extractive'} AI Summary</h3>
          </div>
          <div className="display-area summary-full-text">{summary}</div>
        </div>
      </div>
      {error && <div className="error-toast">{error}</div>}
    </div>
  );
}

export default App;