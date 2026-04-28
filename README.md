# Setup 
## Clone the repo
git clone https://github.com/mahimaa333/CSCE-685.git
cd CSCE-685
## Activate virtual environment
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
## Add E2B_API_KEY and OPENROUTER_API_KEY to .env
## Run full benchmark (baseline mode, 50 problems)
PYTHONPATH=. python evaluation/runner.py --mode baseline --dataset mbpp --limit 50
