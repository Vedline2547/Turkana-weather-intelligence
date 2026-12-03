# Turkana Weather Intelligence 🌦️

### AI-Powered Rainfall Intelligence and Forecasting for Turkana County, Kenya

Turkana Weather Intelligence is a data-driven weather analysis and forecasting platform designed to support climate awareness and informed decision-making across Turkana County, Kenya.

The platform combines historical satellite rainfall observations, machine learning, geospatial analysis, interactive visualizations, and an AI-powered assistant to make weather information more accessible and useful.

It provides rainfall intelligence at both county and sub-county levels, covering all six sub-counties of Turkana.

---

## 🌍 Project Overview

Turkana County experiences highly variable rainfall, making access to reliable historical weather information and localized forecasts important for communities, agriculture, livestock management, and planning.

This project addresses that challenge by transforming historical CHIRPS satellite rainfall data into interactive weather insights and machine-learning-based forecasts.

### Key Objectives

- Analyze historical rainfall patterns across Turkana County.
- Provide localized rainfall insights for all six sub-counties.
- Generate monthly rainfall forecasts using machine learning.
- Visualize geographical and temporal rainfall patterns.
- Provide an AI assistant for exploring weather information.
- Generate downloadable rainfall reports.

---

## ✨ Features

### 1. Historical Rainfall Analysis
- Historical rainfall records from 1981 onward.
- Monthly and annual rainfall summaries.
- Rainfall trends and seasonal climatology.
- County-level and sub-county-level analysis.

### 2. Machine Learning Forecasting
- Random Forest regression model.
- Monthly rainfall forecasting.
- Sub-county-level predictions.
- Historical model evaluation and performance metrics.

### 3. Geospatial Intelligence
- Interactive Turkana County map.
- Six sub-county geographical boundaries.
- Spatial rainfall analysis.
- Geographical comparison of rainfall patterns.

### 4. AI-Powered Weather Assistant
An integrated assistant that helps users explore rainfall information using natural language.

It supports questions about:
- Historical rainfall patterns.
- Monthly and annual rainfall trends.
- Sub-county rainfall comparisons.
- Seasonal climatology.
- Available rainfall forecasts.

### 5. Rainfall Reports
- Generate downloadable PDF rainfall reports.
- Access historical rainfall summaries.
- Explore localized rainfall information.

---

## 🗺️ Geographic Coverage

The platform covers all six sub-counties of Turkana County:

1. Turkana North
2. Turkana West
3. Turkana Central
4. Loima
5. Turkana East
6. Turkana South

---

## 📡 Data Sources

### CHIRPS

The project uses **Climate Hazards Group InfraRed Precipitation with Station Data (CHIRPS)** satellite rainfall data.

Historical rainfall records are processed to generate monthly and annual rainfall summaries for Turkana County and its sub-counties.

CHIRPS data source:

https://www.chc.ucsb.edu/data/chirps

Geographical boundaries are maintained as GeoJSON datasets and used for spatial analysis.

---

## 🧠 Machine Learning

The forecasting component uses a Random Forest regression model trained on historical monthly rainfall observations.

Model evaluation uses:
- Mean Absolute Error (MAE)
- Root Mean Squared Error (RMSE)
- Coefficient of Determination (R²)

The model is evaluated against historical observations to assess its predictive performance.

**Important:** Forecasts are estimates based on historical patterns and should not be interpreted as guaranteed weather outcomes or official meteorological warnings.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend | Flask |
| Machine Learning | Scikit-learn |
| Data Processing | Pandas, NumPy |
| Geospatial Analysis | GeoPandas, Rasterio |
| Visualization | JavaScript, HTML, CSS |
| Mapping | Leaflet |
| AI Assistant | Ollama, Qwen |
| Reporting | ReportLab |
| Data Format | CSV, GeoJSON, GeoTIFF |

---

## 📁 Project Structure

```text
turkana-weather-intelligence/
│
├── app.py
├── requirements.txt
│
├── data/
│   ├── geographic/
│   │   ├── kenya/
│   │   └── turkana/
│   │
│   └── processed/
│       └── rainfall/
│
├── models/
│   └── rainfall/
│       ├── random_forest_model.joblib
│       └── ...
│
├── reports/
│   └── pdf_generator.py
│
├── src/
│   ├── assistant/
│   ├── data_acquisition/
│   ├── data_processing/
│   ├── forecasting/
│   └── geospatial/
│
├── web/
│   ├── static/
│   │   ├── css/
│   │   └── js/
│   │
│   └── templates/
│
├── .gitignore
└── requirements.txt
```

---

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Vedline2547/Turkana-weather-intelligence.git
cd Turkana-weather-intelligence
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the AI assistant

The assistant uses Ollama with Qwen.

Install Ollama:

https://ollama.com/

Pull the model:

```bash
ollama pull qwen2.5:3b
```

Ensure the Ollama service is running.

### 5. Run the application

```bash
python app.py
```

Open your browser at:

```text
http://127.0.0.1:5000
```

---

## 📊 Project Significance

Turkana Weather Intelligence demonstrates how satellite observations, machine learning, geospatial technologies, and large language models can be integrated into a practical climate-information platform.

The project explores the intersection of:

- Artificial Intelligence
- Machine Learning
- Climate Data Science
- Geospatial Intelligence
- Environmental Data Analytics
- AI-Assisted Decision Support

It is designed to make localized weather information more accessible and support data-informed planning in climate-sensitive regions.

---

## 🚧 Future Development

Potential future improvements include:

- Integration of additional meteorological datasets.
- Expansion beyond rainfall into temperature, humidity, wind, and solar radiation.
- Improved forecasting through additional climate variables.
- More comprehensive model validation.
- Enhanced AI-assisted climate interpretation.
- Deployment and wider accessibility.

---

## 👨‍💻 Author

**Vedline Ochieng Odhiambo**

Python Developer | Machine Learning & AI Enthusiast | Civil Engineering Student

- GitHub: https://github.com/Vedline2547
- LinkedIn: https://www.linkedin.com/in/vedline-ochieng-025146290/

---

## 📜 Disclaimer

This platform is an independent data science and machine learning project. Its outputs are intended for informational and research purposes and are not a replacement for official meteorological forecasts, professional advice, or emergency weather alerts.

---

**Built with Python, Machine Learning, Geospatial Intelligence, and AI.**
