# Free AI Agent

This repository demonstrates how to create a simple AI agent using Hermes and NVIDIA NIM inference models. The agent can be used for tasks such as answering questions, generating text, and more.

## Prerequisites

- Python 3.10+
- Hermes Agent installed and configured
- Access to NVIDIA NIM inference endpoints
- Basic knowledge of Python and command line

## Setup

1. Install required Python packages:
   ```bash
   pip install -r requirements.txt
   ```

2. Configure Hermes Agent to use NVIDIA NIM endpoints (see Hermes documentation).

3. Create a configuration file (e.g., `config.json`) with your model settings.

## Usage

Run the agent script:

```bash
python agent.py
```

The script will connect to Hermes, initialize the NIM model, and provide a simple interface for AI interactions.

## Contributing

Feel free to open issues or submit pull requests to improve the documentation or add new features.

## License

This project is licensed under the MIT License. See the LICENSE file for details.