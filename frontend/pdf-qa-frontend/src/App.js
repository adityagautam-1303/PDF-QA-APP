import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Send, Menu, AlertCircle, BookOpen, X } from 'lucide-react';
import './App.css';

// Get API URL from environment variable
const API_URL = process.env.REACT_APP_API_URL || 'http://127.0.0.1:8000';

// Static document content
const STATIC_DOCUMENTS = [
  {
    id: 'doc1',
    title: 'Python Programming Guide',
    content: `Python is a high-level, interpreted programming language known for its simplicity and readability.

Key Features:
- Easy to learn and use
- Extensive standard library
- Supports multiple programming paradigms (OOP, functional, procedural)
- Great for web development, data science, automation, and AI

Popular Python Frameworks:
- Django and Flask for web development
- NumPy and Pandas for data analysis
- TensorFlow and PyTorch for machine learning

Python uses indentation to define code blocks, making it very readable.
Variables are dynamically typed, meaning you don't need to declare their type.`
  },
  {
    id: 'doc2',
    title: 'Machine Learning Basics',
    content: `Machine Learning is a subset of artificial intelligence that enables systems to learn from data.

Types of Machine Learning:
1. Supervised Learning - Learning from labeled data (e.g., classification, regression)
2. Unsupervised Learning - Finding patterns in unlabeled data (e.g., clustering)
3. Reinforcement Learning - Learning through trial and error with rewards

Common Algorithms:
- Linear Regression
- Decision Trees
- Neural Networks
- Support Vector Machines
- K-Means Clustering

Applications:
- Image recognition
- Natural language processing
- Recommendation systems
- Fraud detection
- Autonomous vehicles`
  },
  {
    id: 'doc3',
    title: 'Web Development Guide',
    content: `Web development involves creating websites and web applications.

Frontend Technologies:
- HTML: Structure of web pages
- CSS: Styling and layout
- JavaScript: Interactivity and dynamic content
- React, Vue, Angular: Modern JavaScript frameworks

Backend Technologies:
- Node.js, Python (Django/Flask), Ruby on Rails
- Databases: PostgreSQL, MongoDB, MySQL
- APIs: RESTful, GraphQL

Key Concepts:
- Responsive design for mobile devices
- Client-server architecture
- HTTP protocols and methods (GET, POST, PUT, DELETE)
- Authentication and authorization
- Deployment and hosting`
  }
];

const App = () => {
  const [selectedDoc, setSelectedDoc] = useState('doc1');
  const [question, setQuestion] = useState('');
  const [conversation, setConversation] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  const conversationEndRef = useRef(null);

  useEffect(() => {
    conversationEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [conversation]);

  const handleAskQuestion = async () => {
    if (!question.trim()) return;

    try {
      setIsLoading(true);
      setError(null);

      const newQuestion = question.trim();
      setQuestion('');

      // Add question to conversation immediately
      setConversation(prev => [
        ...prev,
        {
          question: newQuestion,
          answer: null
        }
      ]);

      // Call API
      const response = await axios.post(`${API_URL}/ask_question/`, {
        question: newQuestion,
        doc_id: selectedDoc,
      });

      // Update with answer
      setConversation(prev => {
        const updated = [...prev];
        updated[updated.length - 1].answer = response.data.answer;
        return updated;
      });

    } catch (error) {
      setError('Failed to get answer. Please try again.');
      setConversation(prev => prev.slice(0, -1));
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleAskQuestion();
    }
  };

  const handleDocumentChange = (docId) => {
    setSelectedDoc(docId);
    setConversation([]);
    setIsSidebarOpen(false);
  };

  const selectedDocument = STATIC_DOCUMENTS.find(d => d.id === selectedDoc);

  return (
    <div className="app-container">
      <aside className={`sidebar ${isSidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <h2 className="sidebar-title">Available Documents</h2>
          <button
            className="close-sidebar"
            onClick={() => setIsSidebarOpen(false)}
          >
            <X size={20} />
          </button>
        </div>

        <div className="pdf-list">
          {STATIC_DOCUMENTS.map((doc) => (
            <div
              key={doc.id}
              className={`pdf-item ${doc.id === selectedDoc ? 'active' : ''}`}
              onClick={() => handleDocumentChange(doc.id)}
            >
              <BookOpen className="pdf-icon" size={20} />
              <div className="pdf-info">
                <div className="pdf-name">{doc.title}</div>
              </div>
            </div>
          ))}
        </div>

        {/* Show selected document content */}
        {selectedDocument && (
          <div className="document-preview">
            <h3>Document Content</h3>
            <div className="preview-content">
              <pre>{selectedDocument.content}</pre>
            </div>
          </div>
        )}
      </aside>

      <main className="main-content">
        <header className="header">
          <button
            className="menu-button"
            onClick={() => setIsSidebarOpen(!isSidebarOpen)}
          >
            <Menu size={24} />
          </button>
          <div className="header-title">
            <h1>AI RESOURCE TOOL</h1>
            <p className="subtitle">Ask questions about our knowledge base</p>
          </div>
        </header>

        <div className="conversation">
          {error && (
            <div className="error">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}

          {conversation.length === 0 && (
            <div className="welcome-message">
              <h2>👋 Welcome to AI Resource Tool!</h2>
              <p>Select a document from the sidebar and ask any question about it.</p>
              <div className="sample-questions">
                <h3>Try asking:</h3>
                <ul>
                  <li>"What is Python used for?"</li>
                  <li>"What are the types of machine learning?"</li>
                  <li>"Explain frontend technologies"</li>
                </ul>
              </div>
            </div>
          )}

          {conversation.map((entry, index) => (
            <div key={index} className="message">
              <div className="question">{entry.question}</div>
              {entry.answer !== null ? (
                <div className="answer">{entry.answer}</div>
              ) : (
                <div className="loading">
                  <div className="loading-dot"></div>
                  <div className="loading-dot"></div>
                  <div className="loading-dot"></div>
                </div>
              )}
            </div>
          ))}
          <div ref={conversationEndRef} />
        </div>

        <div className="input-section">
          <div className="input-container">
            <textarea
              className="question-input"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={handleKeyPress}
              placeholder="Ask a question about the selected document..."
              disabled={isLoading}
            />
            <button
              className="send-button"
              onClick={handleAskQuestion}
              disabled={isLoading || !question.trim()}
            >
              <Send size={20} />
            </button>
          </div>
        </div>
      </main>
    </div>
  );
};

export default App;
