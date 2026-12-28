# Tally-AI-Financial-Assistant
AI-powered financial workflow assistant built with Python, Flask, and Llama 3.1 for receipt processing, VAT calculations, and transaction analysis.

## 📌 Project Overview

Tally is an AI-powered financial workflow assistant designed to
simplify the processing and analysis of financial transactions.

The application uses a locally hosted large language model to
extract structured information from pasted receipt and invoice
text.

Extracted financial information is processed through Python-based
validation and calculation logic before being presented for review.

The project explores how artificial intelligence can assist with
financial administration while maintaining human oversight of
transaction approval.

---

## 🎯 Problem Statement

Manual financial recordkeeping can be time-consuming and prone
to errors.

Individuals and small businesses may encounter difficulties with:

- Manually entering receipt and invoice information
- Organising financial transactions
- Identifying duplicate expenses
- Monitoring unusual spending patterns
- Tracking recurring expenses
- Validating financial calculations

Tally explores an AI-assisted approach to addressing these
challenges.

---

## ✨ Key Features

### 🤖 1. AI-Powered Transaction Extraction

- Accepts pasted receipt and invoice text
- Uses a locally hosted language model
- Extracts structured financial transaction information
- Reduces the need for manual data entry

### 🧮 2. VAT Calculation and Validation

- Uses Python for financial calculations
- Separates arithmetic operations from AI-generated responses
- Supports validation of extracted transaction information
- Helps identify inconsistencies before approval

### ✅ 3. Transaction Review and Approval

- Presents extracted information for review
- Supports approval before recording transactions
- Adds approved transactions to an in-memory ledger
- Keeps the user involved in financial decision-making

### 📊 4. Transaction Analysis

Includes candidate detection for:

**Duplicate Transactions**
- Identifies potentially repeated transaction records

**Spending Outliers**
- Flags transactions that may differ significantly from
  typical spending patterns

**Recurring Expenses**
- Identifies transactions that may represent repeated
  or periodic expenses

These detections are intended to assist review rather than
provide definitive financial conclusions.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| Python | Backend processing and financial calculations |
| Flask | Backend web framework |
| JavaScript | Frontend interactions |
| HTML5 | Web application structure |
| CSS3 | Interface styling |
| Ollama | Local language model execution |
| Llama 3.1 | AI-assisted transaction extraction |
| Git | Version control |
| GitHub | Source code hosting |

---

## 🏗️ System Architecture

Tally follows an AI-assisted financial processing workflow:

1. The user pastes receipt or invoice text into the application.
2. Flask receives and processes the input.
3. Ollama runs the locally hosted Llama 3.1 model.
4. The model extracts structured transaction information.
5. Python performs financial calculations and validation.
6. The extracted transaction is presented for user review.
7. Approved transactions are added to an in-memory ledger.
8. The application analyses transactions for potential
   duplicates, outliers and recurring expenses.

### Design Principle

**AI handles information extraction, while deterministic Python
logic handles financial calculations.**

This separation reduces reliance on language models for
arithmetic operations and supports more predictable results.

---

## 🚀 Getting Started

### Prerequisites

To run the application locally, you will need:

- Python 3
- Git
- Ollama
- Llama 3.1
- A modern web browser

### 1. Clone the Repository

```bash
git clone https://github.com/Kmashilo/Tally-AI-Financial-Assistant.git
```

Navigate into the project directory:

```bash
cd Tally-AI-Financial-Assistant
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment.

**Windows:**

```powershell
.venv\Scripts\activate
```

**Linux/macOS:**

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

If the repository contains a `requirements.txt` file:

```bash
pip install -r requirements.txt
```

### 4. Install Ollama

Download Ollama from:

https://ollama.com

After installation, download the language model:

```bash
ollama pull llama3.1
```

Ensure Ollama is running before starting the application.

### 5. Run the Application

Start the Flask application using the appropriate Python
entry point.

For example, if the project uses `app.py`:

```bash
python app.py
```

Open the local address displayed in the terminal.

**Note:** The exact startup command depends on the
repository's file structure.

---

## 📸 Application Screenshots

Screenshots demonstrating the application will be added here.

Recommended screenshots include:

- Application dashboard
- Receipt or invoice text input
- AI-extracted transaction details
- Transaction validation and approval
- Financial ledger
- Duplicate and outlier detection

---

## 🔐 Privacy and Data Handling

Tally uses Ollama to run its language model locally.

Local AI inference allows financial text to be processed
without relying on an external cloud-hosted language model
API for extraction.

The prototype uses an in-memory ledger.

**Important limitations:**

- In-memory transactions are not persistent across restarts.
- The application is a prototype, not a production accounting system.
- AI-extracted information should be reviewed before approval.
- Local model execution does not automatically guarantee
  complete application security.

---

## 🧠 Skills Demonstrated

This project demonstrates practical experience with:

- Python backend development
- Flask web application development
- REST-style application workflows
- JavaScript frontend integration
- Large language model integration
- Local AI model deployment
- Structured information extraction
- Financial data validation
- Transaction processing
- Data analysis
- Human-in-the-loop AI workflows
- Fintech application prototyping

---

## 🔮 Future Improvements

Potential enhancements include:

- Persistent database integration using SQLite or PostgreSQL
- User authentication and account management
- PDF and image receipt uploads
- Optical Character Recognition (OCR)
- Financial dashboards and visualisations
- CSV and Excel exports
- Improved duplicate detection
- More advanced spending analysis
- Automated testing
- Cloud deployment options

---

## 🏆 Project Background

Tally was developed in the context of the
**GUILD SA AI Buildathon at Eduvos Pretoria**.

The project explores the practical application of
artificial intelligence in financial workflows.

It demonstrates how locally hosted language models can
be combined with traditional programming techniques
to support structured financial processing.

---

## 👨‍💻 Developer

### Kholofelo Mashilo

**BSc Information Technology**  
Software Engineering Stream  
Eduvos

Aspiring Software Engineer with interests in:

- Software Engineering
- Artificial Intelligence
- Backend Development
- Cloud Computing
- Financial Technology

**GitHub:**  
https://github.com/Kmashilo

**LinkedIn:**  
https://www.linkedin.com/in/kholofelo-mashilo-859049306

---

## 📄 Disclaimer

Tally is an educational fintech prototype.

It is not intended to replace professional accounting
software or financial advice.

All financial outputs should be reviewed and verified
before being used for financial decisions.

