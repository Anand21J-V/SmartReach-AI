# ============================================================
# ENHANCED AI/ML COMPANIES SCRAPER V4 - COLAB READY
# Multi-source: GitHub API + Google Search (Serper) + Full Curated Data
# IMPROVEMENTS: Better clustering + Industry classification + Clean descriptions
# ============================================================

# !pip install scikit-learn pandas numpy -q

import requests
import pandas as pd
from datetime import datetime
import time
import json
from typing import List, Dict
import re
import warnings
import os
warnings.filterwarnings('ignore')

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import numpy as np

# ==============================
# CONFIGURATION
# ==============================

SERPER_API_KEY = "aa158b24c9b1f42b0709a32b7279ff92d830b9e0"

# Fixed output filename — always the same file, no new file generation
OUTPUT_FILENAME = "FINAL_CLUSTER_MAIN.csv"

# ==============================
# PHASE 1 IMPROVEMENTS
# ==============================

def clean_github_description(project_name: str) -> str:
    """
    Remove technical metadata from GitHub descriptions
    """
    # Remove "Built with X" patterns
    cleaned = re.sub(r'\.\s*Built with [^.]+\.?', '', project_name)
    # Remove "Technologies:" section
    cleaned = re.sub(r'\.\s*Technologies:.*$', '', cleaned)
    # Clean up extra spaces
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def infer_industry_vertical(project_name: str, company_name: str) -> str:
    """
    Infer industry vertical from project description
    """
    text = (project_name + " " + company_name).lower()

    # Industry keyword mapping
    if any(word in text for word in ['healthcare', 'medical', 'hospital', 'patient', 'clinical', 'pharma', 'drug', 'pathology', 'diagnostic']):
        return 'Healthcare & Life Sciences'
    elif any(word in text for word in ['financial', 'finance', 'bank', 'credit', 'lending', 'fraud', 'trading', 'fintech', 'payment']):
        return 'Financial Services'
    elif any(word in text for word in ['retail', 'ecommerce', 'shopping', 'recommendation', 'product', 'customer']):
        return 'Retail & E-commerce'
    elif any(word in text for word in ['manufacturing', 'industrial', 'factory', 'quality control', 'predictive maintenance', 'iot']):
        return 'Manufacturing & Industrial'
    elif any(word in text for word in ['cybersecurity', 'security', 'threat', 'phishing', 'malware', 'vulnerability']):
        return 'Cybersecurity'
    elif any(word in text for word in ['defense', 'military', 'drone', 'surveillance', 'autonomous weapon']):
        return 'Defense & Aerospace'
    elif any(word in text for word in ['legal', 'law', 'contract', 'compliance', 'regulatory']):
        return 'Legal Tech'
    elif any(word in text for word in ['marketing', 'advertising', 'content', 'copywriting', 'brand']):
        return 'Marketing & Advertising'
    elif any(word in text for word in ['autonomous vehicle', 'self-driving', 'lidar', 'automotive']):
        return 'Automotive & Transportation'
    elif any(word in text for word in ['energy', 'utility', 'grid', 'renewable', 'oil', 'gas']):
        return 'Energy & Utilities'
    elif any(word in text for word in ['developer', 'devops', 'github', 'code', 'software engineering', 'api']):
        return 'Developer Tools & Infrastructure'
    elif any(word in text for word in ['open source', 'github', 'library', 'framework']):
        return 'Open Source & Research'
    else:
        return 'General AI/ML Platform'


def infer_use_case(project_name: str) -> str:
    """
    Infer primary use case from project description
    """
    text = project_name.lower()

    if any(word in text for word in ['chatbot', 'conversational', 'virtual assistant', 'voice assistant']):
        return 'Conversational AI'
    elif any(word in text for word in ['computer vision', 'image recognition', 'object detection', 'visual inspection']):
        return 'Computer Vision'
    elif any(word in text for word in ['nlp', 'natural language', 'text analysis', 'sentiment', 'translation']):
        return 'Natural Language Processing'
    elif any(word in text for word in ['predictive', 'forecasting', 'analytics', 'prediction']):
        return 'Predictive Analytics'
    elif any(word in text for word in ['autonomous', 'robotics', 'drone', 'self-driving']):
        return 'Robotics & Autonomous Systems'
    elif any(word in text for word in ['recommendation', 'personalization', 'matching']):
        return 'Recommendation Systems'
    elif any(word in text for word in ['fraud detection', 'anomaly detection', 'threat detection']):
        return 'Fraud & Anomaly Detection'
    elif any(word in text for word in ['automl', 'automated machine learning', 'auto-train']):
        return 'AutoML & Model Training'
    elif any(word in text for word in ['data labeling', 'annotation', 'data preparation']):
        return 'Data Labeling & Preparation'
    elif any(word in text for word in ['mlops', 'model deployment', 'model serving', 'inference']):
        return 'MLOps & Model Deployment'
    elif any(word in text for word in ['search', 'retrieval', 'rag', 'semantic search']):
        return 'Search & Information Retrieval'
    elif any(word in text for word in ['generative', 'generation', 'image generation', 'text generation']):
        return 'Generative AI'
    else:
        return 'General AI/ML'


# ==============================
# GITHUB API SCRAPER
# ==============================

def scrape_github_ai_companies():
    """Enhanced GitHub scraper"""

    print("\n" + "="*70)
    print("🔍 SCRAPING GITHUB FOR AI/ML ORGANIZATIONS")
    print("="*70 + "\n")

    companies = []
    seen_orgs = set()
    base_url = "https://api.github.com/search/repositories"

    headers = {
        'Accept': 'application/vnd.github.v3+json',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    search_queries = [
        'artificial intelligence in:description stars:>2000',
        'machine learning in:description stars:>2000',
        'deep learning in:description stars:>1500',
        'large language model in:description stars:>500',
        'llm in:description stars:>800',
        'computer vision in:description stars:>1000',
        'natural language processing in:description stars:>1000',
    ]

    for query in search_queries:
        print(f"📊 Searching: {query}")
        params = {'q': query, 'sort': 'stars', 'order': 'desc', 'per_page': 30}

        try:
            response = requests.get(base_url, params=params, headers=headers, timeout=15)
            if response.status_code == 200:
                data = response.json()
                repos = data.get('items', [])
                org_count = 0

                for repo in repos:
                    owner = repo.get('owner', {})
                    owner_name = owner.get('login')
                    owner_type = owner.get('type')

                    if owner_type == 'Organization' and owner_name not in seen_orgs:
                        seen_orgs.add(owner_name)
                        org_count += 1

                        repo_name = repo.get('name', '')
                        description = repo.get('description', '')
                        stars = repo.get('stargazers_count', 0)

                        # Build description WITHOUT technical metadata
                        enhanced_desc = f"{repo_name} - "
                        if description:
                            enhanced_desc += description[:300]
                        else:
                            enhanced_desc += "Advanced AI/ML research and development platform"

                        # Clean the description
                        enhanced_desc = clean_github_description(enhanced_desc)

                        companies.append({
                            'Company Name': owner_name,
                            'Project Name': enhanced_desc,
                            'Client': f'Open source community ({stars:,} GitHub stars)'
                        })

                print(f"   ✅ Found {org_count} organizations")
            time.sleep(2)
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            continue

    print(f"\n✅ Total unique organizations: {len(companies)}")
    return companies


# ==============================
# FULL CURATED DATA (250+ ENTRIES)
# ==============================

def get_curated_projects():
    """Full curated project list - ALL entries included"""

    projects = [
        # OpenAI
        {'Company Name': 'OpenAI', 'Project Name': 'ChatGPT - Advanced conversational AI assistant leveraging GPT-4 architecture for enterprise customer support, intelligent content generation, task automation, and real-time problem solving. Supports multiple languages, complex reasoning, code generation, and contextual understanding for businesses worldwide', 'Client': 'Microsoft'},
        {'Company Name': 'OpenAI', 'Project Name': 'ChatGPT - Advanced conversational AI assistant leveraging GPT-4 architecture for enterprise customer support, intelligent content generation, task automation, and real-time problem solving. Supports multiple languages, complex reasoning, code generation, and contextual understanding for businesses worldwide', 'Client': 'Stripe'},
        {'Company Name': 'OpenAI', 'Project Name': 'ChatGPT Enterprise - Secure, enterprise-grade AI platform with enhanced privacy controls, administrative tools, unlimited high-speed GPT-4 access, advanced data analysis capabilities, and dedicated support for business automation and strategic decision-making', 'Client': 'Morgan Stanley'},
        {'Company Name': 'OpenAI', 'Project Name': 'GPT-4 API - State-of-the-art large language model API providing enterprise applications with advanced natural language understanding, generation, summarization, translation, and reasoning capabilities. Supports fine-tuning, embeddings, and multimodal inputs for sophisticated AI integration', 'Client': 'Salesforce'},
        {'Company Name': 'OpenAI', 'Project Name': 'DALL-E - Revolutionary AI image generation system creating original, high-quality images from natural language descriptions. Powers creative content production, marketing materials, product visualization, concept art, and design workflows with unprecedented flexibility and quality', 'Client': 'Microsoft'},
        {'Company Name': 'OpenAI', 'Project Name': 'Codex - Advanced AI-powered code generation and programming assistance system built on GPT architecture. Translates natural language to code, provides intelligent autocomplete, bug detection, code explanation, and supports 12+ programming languages for developer productivity', 'Client': 'GitHub'},
        {'Company Name': 'OpenAI', 'Project Name': 'Whisper - Robust automatic speech recognition system trained on 680,000 hours of multilingual data. Provides accurate transcription, translation, and language identification across 99 languages with superior performance in noisy environments and diverse accents', 'Client': 'Spotify'},

        # Anthropic
        {'Company Name': 'Anthropic', 'Project Name': 'Claude - Constitutional AI assistant designed for safe, helpful, and honest interactions. Excels at complex research, nuanced analysis, creative content generation, coding assistance, and long-form document processing with industry-leading context windows and safety features', 'Client': 'Bridgewater Associates'},
        {'Company Name': 'Anthropic', 'Project Name': 'Claude Pro - Premium AI subscription offering enhanced capabilities including priority access, extended usage limits, early feature access, and advanced analytical capabilities for professional workflows including strategy development, research synthesis, and complex problem solving', 'Client': 'McKinsey & Company'},
        {'Company Name': 'Anthropic', 'Project Name': 'Claude - Constitutional AI assistant designed for safe, helpful, and honest interactions. Excels at complex research, nuanced analysis, creative content generation, coding assistance, and long-form document processing with industry-leading context windows and safety features', 'Client': 'Notion'},
        {'Company Name': 'Anthropic', 'Project Name': 'Claude - Constitutional AI assistant designed for safe, helpful, and honest interactions. Excels at complex research, nuanced analysis, creative content generation, coding assistance, and long-form document processing with industry-leading context windows and safety features', 'Client': 'Quora'},
        {'Company Name': 'Anthropic', 'Project Name': 'Claude - Constitutional AI assistant designed for safe, helpful, and honest interactions. Excels at complex research, nuanced analysis, creative content generation, coding assistance, and long-form document processing with industry-leading context windows and safety features', 'Client': 'DuckDuckGo'},
        {'Company Name': 'Anthropic', 'Project Name': 'Claude Pro - Premium AI subscription offering enhanced capabilities including priority access, extended usage limits, early feature access, and advanced analytical capabilities for professional workflows including strategy development, research synthesis, and complex problem solving', 'Client': 'McKinsey & Company'},

        # ========== Google DeepMind ==========
        {'Company Name': 'Google DeepMind', 'Project Name': 'AlphaFold - Groundbreaking AI system for protein structure prediction achieving atomic-level accuracy. Revolutionizes drug discovery, biological research, and disease understanding by predicting 3D protein structures from amino acid sequences, accelerating pharmaceutical development and scientific research', 'Client': 'Pharmaceutical research institutions'},
        {'Company Name': 'Google DeepMind', 'Project Name': 'AlphaFold - Groundbreaking AI system for protein structure prediction achieving atomic-level accuracy. Revolutionizes drug discovery, biological research, and disease understanding by predicting 3D protein structures from amino acid sequences, accelerating pharmaceutical development and scientific research', 'Client': 'European Molecular Biology Laboratory'},
        {'Company Name': 'Google DeepMind', 'Project Name': 'AlphaGo - Pioneering AI system demonstrating superhuman performance in Go through advanced reinforcement learning and Monte Carlo tree search. Historic achievement in AI showcasing complex strategic reasoning, intuition, and decision-making capabilities applicable to diverse optimization problems', 'Client': 'Google'},
        {'Company Name': 'Google DeepMind', 'Project Name': 'Gemini - Next-generation multimodal AI model seamlessly processing text, images, video, audio, and code. Powers Google products with advanced reasoning, creative generation, sophisticated analysis, and multilingual understanding across diverse applications and use cases', 'Client': 'Google'},
        {'Company Name': 'Google DeepMind', 'Project Name': 'WaveNet - Deep neural network architecture for realistic speech synthesis generating natural-sounding human voices. Powers voice assistants, text-to-speech systems, and accessibility features with unprecedented audio quality, expressiveness, and multilingual support', 'Client': 'Google Assistant'},

        # ========== Meta AI ==========
        {'Company Name': 'Meta AI', 'Project Name': 'Llama - Open-source family of large language models ranging from 7B to 70B+ parameters, enabling researchers and developers to build custom AI applications. Supports commercial use with state-of-the-art performance in reasoning, coding, and multilingual tasks', 'Client': 'Open source community'},
        {'Company Name': 'Meta AI', 'Project Name': 'PyTorch - Leading open-source deep learning framework providing flexible, intuitive tools for AI research and production deployment. Features dynamic computation graphs, extensive model zoo, distributed training, and comprehensive ecosystem for neural network development', 'Client': 'Tesla'},
        {'Company Name': 'Meta AI', 'Project Name': 'PyTorch - Leading open-source deep learning framework providing flexible, intuitive tools for AI research and production deployment. Features dynamic computation graphs, extensive model zoo, distributed training, and comprehensive ecosystem for neural network development', 'Client': 'Uber'},
        {'Company Name': 'Meta AI', 'Project Name': 'Segment Anything (SAM) - Foundation model for image segmentation capable of identifying and isolating any object in images with zero-shot generalization. Enables precise object detection, image editing, medical imaging analysis, and automated annotation workflows', 'Client': 'Research institutions'},
        {'Company Name': 'Meta AI', 'Project Name': 'SeamlessM4T - Massive multilingual multimodal machine translation model supporting speech-to-speech, speech-to-text, text-to-speech, and text-to-text translation across 100+ languages. Enables real-time global communication with high-quality, natural translations', 'Client': 'Global enterprises'},

        # ========== Scale AI ==========
        {'Company Name': 'Scale AI', 'Project Name': 'Data Labeling Platform - Enterprise-grade data annotation platform combining human expertise with AI-assisted tools for high-quality training data. Supports computer vision, NLP, and generative AI use cases with quality guarantees, rapid turnaround, and scalable workforce management', 'Client': 'OpenAI'},
        {'Company Name': 'Scale AI', 'Project Name': 'Data Labeling Platform - Enterprise-grade data annotation platform combining human expertise with AI-assisted tools for high-quality training data. Supports computer vision, NLP, and generative AI use cases with quality guarantees, rapid turnaround, and scalable workforce management', 'Client': 'Meta'},
        {'Company Name': 'Scale AI', 'Project Name': 'Data Labeling Platform - Enterprise-grade data annotation platform combining human expertise with AI-assisted tools for high-quality training data. Supports computer vision, NLP, and generative AI use cases with quality guarantees, rapid turnaround, and scalable workforce management', 'Client': 'Microsoft'},
        {'Company Name': 'Scale AI', 'Project Name': 'Autonomous Vehicle Data - Specialized 3D sensor data annotation for self-driving car development including LiDAR point cloud labeling, camera image annotation, sensor fusion, and scenario-based validation. Accelerates autonomous vehicle testing and deployment with precise ground truth data', 'Client': 'Toyota'},
        {'Company Name': 'Scale AI', 'Project Name': 'Autonomous Vehicle Data - Specialized 3D sensor data annotation for self-driving car development including LiDAR point cloud labeling, camera image annotation, sensor fusion, and scenario-based validation. Accelerates autonomous vehicle testing and deployment with precise ground truth data', 'Client': 'General Motors'},
        {'Company Name': 'Scale AI', 'Project Name': 'Autonomous Vehicle Data - Specialized 3D sensor data annotation for self-driving car development including LiDAR point cloud labeling, camera image annotation, sensor fusion, and scenario-based validation. Accelerates autonomous vehicle testing and deployment with precise ground truth data', 'Client': 'Waymo'},
        {'Company Name': 'Scale AI', 'Project Name': 'Defense AI Solutions - Secure, compliant data labeling and AI infrastructure for defense and intelligence applications. Provides classified data handling, specialized annotation for geospatial intelligence, object recognition, and mission-critical AI model development', 'Client': 'US Air Force'},
        {'Company Name': 'Scale AI', 'Project Name': 'Defense AI Solutions - Secure, compliant data labeling and AI infrastructure for defense and intelligence applications. Provides classified data handling, specialized annotation for geospatial intelligence, object recognition, and mission-critical AI model development', 'Client': 'US Department of Defense'},
        {'Company Name': 'Scale AI', 'Project Name': 'Generative AI Data - RLHF (Reinforcement Learning from Human Feedback) data creation, prompt engineering, response ranking, and red teaming for training and fine-tuning large language models. Ensures model safety, accuracy, and alignment with human preferences', 'Client': 'Cohere'},

        # ========== Hugging Face ==========
        {'Company Name': 'Hugging Face', 'Project Name': 'Transformers Library - Open-source library providing 100,000+ pretrained models for NLP, computer vision, and audio tasks. Includes BERT, GPT, T5, CLIP, Whisper with easy-to-use APIs, model cards, datasets, and deployment tools for democratizing AI development', 'Client': 'Bloomberg'},
        {'Company Name': 'Hugging Face', 'Project Name': 'Transformers Library - Open-source library providing 100,000+ pretrained models for NLP, computer vision, and audio tasks. Includes BERT, GPT, T5, CLIP, Whisper with easy-to-use APIs, model cards, datasets, and deployment tools for democratizing AI development', 'Client': 'Intel'},
        {'Company Name': 'Hugging Face', 'Project Name': 'Transformers Library - Open-source library providing 100,000+ pretrained models for NLP, computer vision, and audio tasks. Includes BERT, GPT, T5, CLIP, Whisper with easy-to-use APIs, model cards, datasets, and deployment tools for democratizing AI development', 'Client': 'Grammarly'},
        {'Company Name': 'Hugging Face', 'Project Name': 'Inference Endpoints - Managed infrastructure for deploying machine learning models with automatic scaling, hardware optimization, and enterprise security. Supports rapid deployment of any Hugging Face model to production with monitoring, versioning, and cost optimization', 'Client': 'eBay'},
        {'Company Name': 'Hugging Face', 'Project Name': 'Inference Endpoints - Managed infrastructure for deploying machine learning models with automatic scaling, hardware optimization, and enterprise security. Supports rapid deployment of any Hugging Face model to production with monitoring, versioning, and cost optimization', 'Client': 'The Washington Post'},
        {'Company Name': 'Hugging Face', 'Project Name': 'AutoTrain - No-code automated machine learning platform for training custom NLP, computer vision, and tabular models. Simplifies model development with automatic hyperparameter tuning, data preprocessing, and one-click deployment for non-ML experts', 'Client': 'Startups and researchers'},

        # ========== Cohere ==========
        {'Company Name': 'Cohere', 'Project Name': 'Enterprise LLM Platform - Production-ready large language models optimized for business applications including generation, classification, semantic search, and summarization. Provides multilingual support, customization, fine-tuning capabilities, and enterprise-grade security and compliance', 'Client': 'Oracle'},
        {'Company Name': 'Cohere', 'Project Name': 'Enterprise LLM Platform - Production-ready large language models optimized for business applications including generation, classification, semantic search, and summarization. Provides multilingual support, customization, fine-tuning capabilities, and enterprise-grade security and compliance', 'Client': 'Spotify'},
        {'Company Name': 'Cohere', 'Project Name': 'Enterprise LLM Platform - Production-ready large language models optimized for business applications including generation, classification, semantic search, and summarization. Provides multilingual support, customization, fine-tuning capabilities, and enterprise-grade security and compliance', 'Client': 'Salesforce'},
        {'Company Name': 'Cohere', 'Project Name': 'Semantic Search - AI-powered information retrieval system understanding context and intent beyond keyword matching. Enables natural language queries across documents, databases, and knowledge bases with superior relevance ranking and multilingual understanding', 'Client': 'LivePerson'},
        {'Company Name': 'Cohere', 'Project Name': 'Content Generation API - Production-grade text generation for marketing copy, product descriptions, email campaigns, and creative content. Maintains brand voice, handles multiple languages, and integrates seamlessly into content workflows with quality controls', 'Client': 'Jasper'},

        # ========== Jasper AI ==========
        {'Company Name': 'Jasper AI', 'Project Name': 'AI Marketing Copilot - Comprehensive content creation platform for marketing teams featuring 50+ templates, brand voice customization, SEO optimization, multi-channel campaign creation, and collaboration tools. Accelerates content production while maintaining quality and consistency', 'Client': 'IBM'},
        {'Company Name': 'Jasper AI', 'Project Name': 'AI Marketing Copilot - Comprehensive content creation platform for marketing teams featuring 50+ templates, brand voice customization, SEO optimization, multi-channel campaign creation, and collaboration tools. Accelerates content production while maintaining quality and consistency', 'Client': 'Airbnb'},
        {'Company Name': 'Jasper AI', 'Project Name': 'AI Marketing Copilot - Comprehensive content creation platform for marketing teams featuring 50+ templates, brand voice customization, SEO optimization, multi-channel campaign creation, and collaboration tools. Accelerates content production while maintaining quality and consistency', 'Client': 'Google'},
        {'Company Name': 'Jasper AI', 'Project Name': 'AI Marketing Copilot - Comprehensive content creation platform for marketing teams featuring 50+ templates, brand voice customization, SEO optimization, multi-channel campaign creation, and collaboration tools. Accelerates content production while maintaining quality and consistency', 'Client': 'Logitech'},
        {'Company Name': 'Jasper AI', 'Project Name': 'Brand Voice AI - Advanced system for maintaining consistent brand messaging and tone across all marketing materials. Learns from existing content, enforces style guidelines, and ensures on-brand communication across teams and channels with automated quality checks', 'Client': 'Canva'},
        {'Company Name': 'Jasper AI', 'Project Name': 'Brand Voice AI - Advanced system for maintaining consistent brand messaging and tone across all marketing materials. Learns from existing content, enforces style guidelines, and ensures on-brand communication across teams and channels with automated quality checks', 'Client': 'Zendesk'},

        # ========== Stability AI ==========
        {'Company Name': 'Stability AI', 'Project Name': 'Stable Diffusion - Open-source text-to-image generation model producing high-quality, diverse images from text prompts. Features inpainting, outpainting, image-to-image translation, and style transfer capabilities. Powers creative workflows across design, marketing, and entertainment industries', 'Client': 'Adobe'},
        {'Company Name': 'Stability AI', 'Project Name': 'Stable Diffusion - Open-source text-to-image generation model producing high-quality, diverse images from text prompts. Features inpainting, outpainting, image-to-image translation, and style transfer capabilities. Powers creative workflows across design, marketing, and entertainment industries', 'Client': 'Canva'},
        {'Company Name': 'Stability AI', 'Project Name': 'Stable Video - AI-powered video generation and editing platform creating dynamic video content from text descriptions, images, or existing footage. Supports motion synthesis, video-to-video transformation, and automated editing for content creators and media professionals', 'Client': 'Creative professionals and production studios'},
        {'Company Name': 'Stability AI', 'Project Name': 'StableCode - Large language model specialized for code generation, completion, and explanation across multiple programming languages. Provides context-aware suggestions, bug detection, code refactoring, and documentation generation for developer productivity', 'Client': 'Developers and software engineering teams'},

        # ========== Runway ==========
        {'Company Name': 'Runway', 'Project Name': 'Gen-2 Video AI - Next-generation text-to-video and image-to-video synthesis platform creating realistic video content from natural language descriptions. Features motion control, style transfer, temporal consistency, and multi-modal editing for professional video production', 'Client': 'The New York Times'},
        {'Company Name': 'Runway', 'Project Name': 'Gen-2 Video AI - Next-generation text-to-video and image-to-video synthesis platform creating realistic video content from natural language descriptions. Features motion control, style transfer, temporal consistency, and multi-modal editing for professional video production', 'Client': 'Getty Images'},
        {'Company Name': 'Runway', 'Project Name': 'AI Video Effects - Professional-grade special effects and post-production automation including background removal, object tracking, rotoscoping, color grading, and visual effects generation. Dramatically reduces post-production time while maintaining cinematic quality', 'Client': 'TikTok content creators and influencers'},
        {'Company Name': 'Runway', 'Project Name': 'AI Video Effects - Professional-grade special effects and post-production automation including background removal, object tracking, rotoscoping, color grading, and visual effects generation. Dramatically reduces post-production time while maintaining cinematic quality', 'Client': 'YouTube creators and production companies'},

        # ========== Synthesia ==========
        {'Company Name': 'Synthesia', 'Project Name': 'AI Video Platform - Synthetic video creation platform with 140+ AI avatars speaking 120+ languages. Transforms text scripts into professional videos without cameras, actors, or studios. Ideal for training videos, marketing content, and personalized communications at scale', 'Client': 'BBC'},
        {'Company Name': 'Synthesia', 'Project Name': 'AI Video Platform - Synthetic video creation platform with 140+ AI avatars speaking 120+ languages. Transforms text scripts into professional videos without cameras, actors, or studios. Ideal for training videos, marketing content, and personalized communications at scale', 'Client': 'Reuters'},
        {'Company Name': 'Synthesia', 'Project Name': 'Training Videos AI - Automated employee training content generation with AI presenters, multilingual support, and brand customization. Creates engaging learning materials, compliance videos, and onboarding content quickly and cost-effectively for global workforces', 'Client': 'BSH Home Appliances'},
        {'Company Name': 'Synthesia', 'Project Name': 'Training Videos AI - Automated employee training content generation with AI presenters, multilingual support, and brand customization. Creates engaging learning materials, compliance videos, and onboarding content quickly and cost-effectively for global workforces', 'Client': 'Zoom'},
        {'Company Name': 'Synthesia', 'Project Name': 'Training Videos AI - Automated employee training content generation with AI presenters, multilingual support, and brand customization. Creates engaging learning materials, compliance videos, and onboarding content quickly and cost-effectively for global workforces', 'Client': 'Xerox'},

        # ========== DataRobot ==========
        {'Company Name': 'DataRobot', 'Project Name': 'AutoML Platform - Enterprise automated machine learning platform accelerating model development from data preparation through deployment. Features automated feature engineering, algorithm selection, hyperparameter tuning, and model explainability for rapid AI application delivery', 'Client': 'United Airlines'},
        {'Company Name': 'DataRobot', 'Project Name': 'AutoML Platform - Enterprise automated machine learning platform accelerating model development from data preparation through deployment. Features automated feature engineering, algorithm selection, hyperparameter tuning, and model explainability for rapid AI application delivery', 'Client': 'Lenovo'},
        {'Company Name': 'DataRobot', 'Project Name': 'Predictive Maintenance - AI-powered equipment failure prediction and prevention system analyzing sensor data, maintenance records, and operational patterns. Optimizes maintenance schedules, reduces downtime, extends asset life, and prevents costly emergency repairs', 'Client': 'Deloitte'},
        {'Company Name': 'DataRobot', 'Project Name': 'Healthcare Analytics - Advanced patient outcome prediction and risk assessment platform using machine learning. Identifies high-risk patients, optimizes treatment plans, predicts readmissions, and improves care quality while reducing costs', 'Client': 'Humana'},
        {'Company Name': 'DataRobot', 'Project Name': 'Financial Services AI - Comprehensive credit risk modeling, fraud detection, and customer analytics solution. Provides real-time decisioning, regulatory compliance, model governance, and continuous monitoring for financial institutions', 'Client': 'Capital One'},

        # ========== C3.ai ==========
        {'Company Name': 'C3.ai', 'Project Name': 'Predictive Maintenance - Industrial IoT and AI platform for equipment monitoring, failure prediction, and maintenance optimization. Analyzes sensor data, operational patterns, and historical failures to prevent unplanned downtime and optimize maintenance schedules across manufacturing facilities', 'Client': 'Shell'},
        {'Company Name': 'C3.ai', 'Project Name': 'Predictive Maintenance - Industrial IoT and AI platform for equipment monitoring, failure prediction, and maintenance optimization. Analyzes sensor data, operational patterns, and historical failures to prevent unplanned downtime and optimize maintenance schedules across manufacturing facilities', 'Client': '3M'},
        {'Company Name': 'C3.ai', 'Project Name': 'Supply Chain Optimization - AI-powered logistics, inventory management, and demand forecasting platform. Optimizes procurement, reduces stockouts, minimizes excess inventory, and improves supply chain resilience through predictive analytics and scenario modeling', 'Client': 'Raytheon'},
        {'Company Name': 'C3.ai', 'Project Name': 'Energy Management - Smart grid optimization and demand forecasting system using AI and machine learning. Predicts energy consumption patterns, optimizes distribution, integrates renewable sources, and reduces operational costs for utility companies', 'Client': 'Con Edison'},
        {'Company Name': 'C3.ai', 'Project Name': 'Defense AI - Military asset tracking, operational optimization, and readiness management platform. Provides predictive analytics for equipment maintenance, supply chain optimization, and strategic resource allocation for defense organizations', 'Client': 'US Air Force'},
        {'Company Name': 'C3.ai', 'Project Name': 'Manufacturing AI - Production optimization, quality control, and yield improvement platform using real-time data analysis. Reduces defects, increases throughput, optimizes energy consumption, and improves overall equipment effectiveness', 'Client': 'Koch Industries'},

        # ========== Databricks ==========
        {'Company Name': 'Databricks', 'Project Name': 'Lakehouse Platform - Unified data engineering, analytics, and AI platform combining data warehouse and data lake capabilities. Provides collaborative workspace, automated data pipelines, real-time analytics, and machine learning at scale on cloud infrastructure', 'Client': 'Shell'},
        {'Company Name': 'Databricks', 'Project Name': 'Lakehouse Platform - Unified data engineering, analytics, and AI platform combining data warehouse and data lake capabilities. Provides collaborative workspace, automated data pipelines, real-time analytics, and machine learning at scale on cloud infrastructure', 'Client': 'Comcast'},
        {'Company Name': 'Databricks', 'Project Name': 'ML Runtime - Collaborative machine learning development environment with built-in AutoML, distributed training, experiment tracking, and model serving. Accelerates ML workflows from experimentation to production deployment with enterprise governance', 'Client': 'H&M'},
        {'Company Name': 'Databricks', 'Project Name': 'Delta Lake - Open-source storage layer providing ACID transactions, scalable metadata handling, and unified batch/streaming data processing. Ensures data reliability, consistency, and quality for enterprise data lakes with time travel and schema evolution', 'Client': 'Nationwide'},
        {'Company Name': 'Databricks', 'Project Name': 'Delta Lake - Open-source storage layer providing ACID transactions, scalable metadata handling, and unified batch/streaming data processing. Ensures data reliability, consistency, and quality for enterprise data lakes with time travel and schema evolution', 'Client': 'Regeneron'},
        {'Company Name': 'Databricks', 'Project Name': 'MLflow - Open-source MLOps platform for managing end-to-end machine learning lifecycle including experiment tracking, model packaging, versioning, and deployment. Supports any ML library and deployment environment with centralized model registry', 'Client': 'Accenture'},

        # ========== Palantir ==========
        {'Company Name': 'Palantir', 'Project Name': 'Gotham - Integrated data analysis platform for defense, intelligence, and law enforcement combining disparate data sources into unified operational picture. Provides advanced analytics, link analysis, geospatial intelligence, and secure collaboration for mission-critical operations', 'Client': 'US Army'},
        {'Company Name': 'Palantir', 'Project Name': 'Gotham - Integrated data analysis platform for defense, intelligence, and law enforcement combining disparate data sources into unified operational picture. Provides advanced analytics, link analysis, geospatial intelligence, and secure collaboration for mission-critical operations', 'Client': 'CIA'},
        {'Company Name': 'Palantir', 'Project Name': 'Foundry - Enterprise data integration and analytics platform enabling data-driven decision making across organizations. Combines data engineering, analytics, AI/ML, and application development in unified platform with robust governance and security', 'Client': 'Airbus'},
        {'Company Name': 'Palantir', 'Project Name': 'Foundry - Enterprise data integration and analytics platform enabling data-driven decision making across organizations. Combines data engineering, analytics, AI/ML, and application development in unified platform with robust governance and security', 'Client': 'Ferrari'},
        {'Company Name': 'Palantir', 'Project Name': 'Energy Optimization - Oil and gas production analytics and optimization platform analyzing well performance, reservoir data, and operational metrics. Maximizes production efficiency, reduces costs, and optimizes resource allocation for energy companies', 'Client': 'BP'},
        {'Company Name': 'Palantir', 'Project Name': 'Apollo - Continuous integration and deployment platform for AI applications providing automated testing, version control, and seamless updates across on-premise and cloud environments. Ensures reliable, secure software delivery for enterprise applications', 'Client': 'NHS'},

        # ========== UiPath ==========
        {'Company Name': 'UiPath', 'Project Name': 'RPA Platform - Enterprise robotic process automation platform with AI-powered decision making, computer vision, and natural language processing. Automates repetitive tasks, integrates legacy systems, and scales digital transformation across organizations', 'Client': 'Google'},
        {'Company Name': 'UiPath', 'Project Name': 'RPA Platform - Enterprise robotic process automation platform with AI-powered decision making, computer vision, and natural language processing. Automates repetitive tasks, integrates legacy systems, and scales digital transformation across organizations', 'Client': 'NASA'},
        {'Company Name': 'UiPath', 'Project Name': 'Document Understanding - Intelligent document processing combining OCR, NLP, and machine learning for automated data extraction from invoices, forms, contracts, and unstructured documents. Eliminates manual data entry and accelerates document-intensive workflows', 'Client': 'Walmart'},
        {'Company Name': 'UiPath', 'Project Name': 'Task Mining - Automated process discovery and optimization using computer vision and AI to analyze user interactions. Identifies automation opportunities, documents processes, and measures efficiency gains for continuous improvement', 'Client': 'Uber'},
        {'Company Name': 'UiPath', 'Project Name': 'Task Mining - Automated process discovery and optimization using computer vision and AI to analyze user interactions. Identifies automation opportunities, documents processes, and measures efficiency gains for continuous improvement', 'Client': 'Chevron'},
        {'Company Name': 'UiPath', 'Project Name': 'Communications Mining - NLP-powered email and chat automation extracting insights from customer communications. Automates response routing, sentiment analysis, and identifies process improvement opportunities from unstructured communication data', 'Client': 'Virgin Media'},

        # ========== Darktrace ==========
        {'Company Name': 'Darktrace', 'Project Name': 'Cyber AI - Self-learning AI platform for autonomous threat detection and response using unsupervised machine learning. Identifies novel attacks, insider threats, and zero-day exploits in real-time by understanding normal network behavior patterns', 'Client': 'Coca-Cola'},
        {'Company Name': 'Darktrace', 'Project Name': 'Cyber AI - Self-learning AI platform for autonomous threat detection and response using unsupervised machine learning. Identifies novel attacks, insider threats, and zero-day exploits in real-time by understanding normal network behavior patterns', 'Client': 'DLA Piper'},
        {'Company Name': 'Darktrace', 'Project Name': 'Antigena - Automated incident response and threat neutralization system taking autonomous action against cyber threats. Responds to attacks in seconds, contains breaches, and prevents lateral movement while maintaining business operations', 'Client': 'Toshiba'},
        {'Company Name': 'Darktrace', 'Project Name': 'Industrial AI - OT/ICS security for manufacturing and critical infrastructure detecting threats to operational technology. Protects SCADA systems, industrial controls, and manufacturing equipment from cyberattacks without disrupting operations', 'Client': 'City of Las Vegas'},
        {'Company Name': 'Darktrace', 'Project Name': 'Email Security - AI-powered email threat detection identifying sophisticated phishing, business email compromise, and account takeover attempts. Analyzes email patterns, linguistic anomalies, and sender behavior for advanced threat prevention', 'Client': 'McLaren Racing'},

        # ========== Samsara ==========
        {'Company Name': 'Samsara', 'Project Name': 'Fleet Management IoT - Comprehensive real-time vehicle tracking, telematics, and analytics platform using AI-powered insights. Optimizes routes, reduces fuel costs, improves driver safety, and provides complete visibility into fleet operations', 'Client': 'Anheuser-Busch'},
        {'Company Name': 'Samsara', 'Project Name': 'Fleet Management IoT - Comprehensive real-time vehicle tracking, telematics, and analytics platform using AI-powered insights. Optimizes routes, reduces fuel costs, improves driver safety, and provides complete visibility into fleet operations', 'Client': 'DHL'},
        {'Company Name': 'Samsara', 'Project Name': 'Safety AI - AI-powered driver safety monitoring and coaching system using dash cams, computer vision, and behavioral analytics. Prevents accidents, reduces liability, improves driver behavior, and ensures regulatory compliance', 'Client': 'Sysco'},
        {'Company Name': 'Samsara', 'Project Name': 'Route Optimization - AI-driven logistics and delivery route planning optimizing for time, fuel efficiency, and delivery windows. Dynamically adjusts routes based on traffic, weather, and real-time conditions to maximize fleet efficiency', 'Client': 'PepsiCo'},
        {'Company Name': 'Samsara', 'Project Name': 'Equipment Monitoring - IoT sensors and predictive analytics for industrial equipment tracking temperature, runtime, and performance metrics. Prevents breakdowns, optimizes maintenance, and extends asset life through data-driven insights', 'Client': 'Kiewit'},

        # ========== Moveworks ==========
        {'Company Name': 'Moveworks', 'Project Name': 'AI Employee Support - Conversational AI platform for automated IT helpdesk and employee support using advanced NLP. Resolves tickets instantly, provides self-service solutions, and integrates with enterprise systems for 24/7 support automation', 'Client': 'Broadcom'},
        {'Company Name': 'Moveworks', 'Project Name': 'AI Employee Support - Conversational AI platform for automated IT helpdesk and employee support using advanced NLP. Resolves tickets instantly, provides self-service solutions, and integrates with enterprise systems for 24/7 support automation', 'Client': 'DocuSign'},
        {'Company Name': 'Moveworks', 'Project Name': 'Workflow Automation - Self-service employee portal with AI assistance for HR, IT, and business processes. Automates approvals, onboarding, access requests, and common tasks while learning from employee interactions for continuous improvement', 'Client': 'Hearst'},
        {'Company Name': 'Moveworks', 'Project Name': 'Workflow Automation - Self-service employee portal with AI assistance for HR, IT, and business processes. Automates approvals, onboarding, access requests, and common tasks while learning from employee interactions for continuous improvement', 'Client': 'Palo Alto Networks'},
        {'Company Name': 'Moveworks', 'Project Name': 'Creator Studio - No-code AI workflow builder enabling teams to create custom automation and conversational experiences. Democratizes AI development with visual tools, pre-built integrations, and enterprise-grade security', 'Client': 'Equinix'},

        # ========== Harvey ==========
        {'Company Name': 'Harvey', 'Project Name': 'Legal AI Assistant - Domain-specific AI for legal research, document analysis, and legal writing. Trained on vast legal corpus providing case law research, contract review, regulatory analysis, and legal memoranda drafting for law firms and legal departments', 'Client': 'Allen & Overy'},
        {'Company Name': 'Harvey', 'Project Name': 'Legal AI Assistant - Domain-specific AI for legal research, document analysis, and legal writing. Trained on vast legal corpus providing case law research, contract review, regulatory analysis, and legal memoranda drafting for law firms and legal departments', 'Client': 'PwC'},
        {'Company Name': 'Harvey', 'Project Name': 'Contract Analysis - Automated contract review and risk assessment identifying key clauses, obligations, and potential issues. Accelerates due diligence, ensures compliance, and provides intelligent summaries of complex legal documents', 'Client': "O'Melveny & Myers"},
        {'Company Name': 'Harvey', 'Project Name': 'Regulatory Compliance - AI-powered monitoring of regulatory changes and compliance requirements across jurisdictions. Tracks legal developments, assesses impact, and provides actionable guidance for maintaining regulatory compliance', 'Client': 'Macfarlanes'},

        # ========== Glean ==========
        {'Company Name': 'Glean', 'Project Name': 'Enterprise Search AI - Unified AI-powered search across all company applications, documents, and data sources. Uses semantic understanding and personalization to deliver relevant results instantly, breaking down information silos', 'Client': 'Uber'},
        {'Company Name': 'Glean', 'Project Name': 'Enterprise Search AI - Unified AI-powered search across all company applications, documents, and data sources. Uses semantic understanding and personalization to deliver relevant results instantly, breaking down information silos', 'Client': 'Reddit'},
        {'Company Name': 'Glean', 'Project Name': 'Knowledge Discovery - AI-powered information retrieval and intelligent recommendations surfacing relevant knowledge when needed. Learns from user behavior, connects related information, and proactively suggests helpful content', 'Client': 'Confluent'},
        {'Company Name': 'Glean', 'Project Name': 'Knowledge Discovery - AI-powered information retrieval and intelligent recommendations surfacing relevant knowledge when needed. Learns from user behavior, connects related information, and proactively suggests helpful content', 'Client': 'Databricks'},
        {'Company Name': 'Glean', 'Project Name': 'AI Answers - Conversational AI for workplace questions providing instant, accurate answers from company knowledge base. Synthesizes information from multiple sources, cites references, and learns from feedback', 'Client': 'Plaid'},

        # ========== Abnormal Security ==========
        {'Company Name': 'Abnormal Security', 'Project Name': 'Email Security AI - Behavioral AI platform for advanced phishing, business email compromise, and account takeover detection. Analyzes email patterns, sender behavior, and content using AI to block sophisticated threats missed by traditional security', 'Client': 'Xerox'},
        {'Company Name': 'Abnormal Security', 'Project Name': 'Email Security AI - Behavioral AI platform for advanced phishing, business email compromise, and account takeover detection. Analyzes email patterns, sender behavior, and content using AI to block sophisticated threats missed by traditional security', 'Client': 'Snowflake'},
        {'Company Name': 'Abnormal Security', 'Project Name': 'Business Email Compromise - AI-powered fraud prevention detecting financial fraud, vendor impersonation, and executive impersonation attacks. Protects organizations from wire fraud and social engineering attacks through behavioral analysis', 'Client': 'Chipotle'},
        {'Company Name': 'Abnormal Security', 'Project Name': 'Supply Chain Email Protection - Third-party email security monitoring communications with vendors, partners, and suppliers. Detects compromised accounts, suspicious requests, and supply chain attacks in external communications', 'Client': 'Maersk'},

        # ========== Weights & Biases ==========
        {'Company Name': 'Weights & Biases', 'Project Name': 'MLOps Platform - Comprehensive experiment tracking, visualization, and collaboration platform for machine learning teams. Tracks metrics, hyperparameters, model versions, and datasets with interactive dashboards for reproducible ML research', 'Client': 'OpenAI'},
        {'Company Name': 'Weights & Biases', 'Project Name': 'MLOps Platform - Comprehensive experiment tracking, visualization, and collaboration platform for machine learning teams. Tracks metrics, hyperparameters, model versions, and datasets with interactive dashboards for reproducible ML research', 'Client': 'Toyota Research'},
        {'Company Name': 'Weights & Biases', 'Project Name': 'Model Registry - Centralized version control and deployment tracking for ML models with lineage tracking, A/B testing, and performance monitoring. Manages model lifecycle from development through production deployment', 'Client': 'NVIDIA'},
        {'Company Name': 'Weights & Biases', 'Project Name': 'Model Registry - Centralized version control and deployment tracking for ML models with lineage tracking, A/B testing, and performance monitoring. Manages model lifecycle from development through production deployment', 'Client': 'Samsung'},
        {'Company Name': 'Weights & Biases', 'Project Name': 'Sweeps - Automated hyperparameter optimization using Bayesian search, grid search, and random search. Finds optimal model configurations faster with intelligent search strategies and parallel execution', 'Client': 'Lyft'},

        # ========== Replicate ==========
        {'Company Name': 'Replicate', 'Project Name': 'ML Model Deployment - Cloud platform for running machine learning models via simple API without infrastructure management. Deploy any open-source model instantly with automatic scaling, versioning, and cost optimization', 'Client': 'Photoroom'},
        {'Company Name': 'Replicate', 'Project Name': 'ML Model Deployment - Cloud platform for running machine learning models via simple API without infrastructure management. Deploy any open-source model instantly with automatic scaling, versioning, and cost optimization', 'Client': 'Luma AI'},
        {'Company Name': 'Replicate', 'Project Name': 'Open Source Models - Marketplace of community-built ML models for image generation, language processing, video synthesis, and more. Access state-of-the-art models without training infrastructure or ML expertise', 'Client': 'Diagram'},
        {'Company Name': 'Replicate', 'Project Name': 'Flux Image Generation - State-of-the-art image generation API featuring latest diffusion models, controlnets, and fine-tuned variants. Produces photorealistic images, artwork, and designs with unprecedented quality and control', 'Client': 'AI Builders and startups'},

        # ========== Observe.AI ==========
        {'Company Name': 'Observe.AI', 'Project Name': 'Voice AI Analytics - Real-time call center quality monitoring, coaching, and analytics using speech recognition and NLP. Evaluates 100% of conversations, identifies coaching opportunities, and ensures compliance across customer interactions', 'Client': 'Accolade'},
        {'Company Name': 'Observe.AI', 'Project Name': 'Voice AI Analytics - Real-time call center quality monitoring, coaching, and analytics using speech recognition and NLP. Evaluates 100% of conversations, identifies coaching opportunities, and ensures compliance across customer interactions', 'Client': 'Root Insurance'},
        {'Company Name': 'Observe.AI', 'Project Name': 'Agent Coaching AI - Automated performance improvement recommendations and personalized coaching based on conversation analysis. Identifies skill gaps, best practices, and provides targeted feedback for agent development', 'Client': 'Tripadvisor'},
        {'Company Name': 'Observe.AI', 'Project Name': 'Auto QA - Automated quality assurance for customer interactions evaluating adherence to scripts, compliance requirements, and quality standards. Provides objective, consistent scoring across all customer touchpoints', 'Client': 'Highmark Health'},

        # ========== Checkr ==========
        {'Company Name': 'Checkr', 'Project Name': 'Background Check AI - Modern, AI-powered employment background screening platform providing criminal records, employment verification, education verification, and drug testing. Delivers faster, more accurate results with better candidate experience', 'Client': 'Uber'},
        {'Company Name': 'Checkr', 'Project Name': 'Background Check AI - Modern, AI-powered employment background screening platform providing criminal records, employment verification, education verification, and drug testing. Delivers faster, more accurate results with better candidate experience', 'Client': 'Instacart'},
        {'Company Name': 'Checkr', 'Project Name': 'Continuous Monitoring - Ongoing employee screening and compliance tracking detecting new criminal records or regulatory issues. Ensures workforce compliance and reduces risk through automated, real-time monitoring', 'Client': 'Lyft'},
        {'Company Name': 'Checkr', 'Project Name': 'Continuous Monitoring - Ongoing employee screening and compliance tracking detecting new criminal records or regulatory issues. Ensures workforce compliance and reduces risk through automated, real-time monitoring', 'Client': 'Coinbase'},
        {'Company Name': 'Checkr', 'Project Name': 'I-9 Verification - Automated employment eligibility verification streamlining Form I-9 compliance. Uses OCR, document verification, and automated workflows to ensure immigration compliance and reduce audit risk', 'Client': 'DoorDash'},

        # ========== Healthcare AI ==========
        {'Company Name': 'Viz.ai', 'Project Name': 'Stroke Detection AI - FDA-cleared AI for real-time stroke detection in CT scans alerting specialists immediately when large vessel occlusion detected. Reduces time to treatment, improves patient outcomes, and saves lives through rapid triage', 'Client': 'Mount Sinai'},
        {'Company Name': 'Viz.ai', 'Project Name': 'Stroke Detection AI - FDA-cleared AI for real-time stroke detection in CT scans alerting specialists immediately when large vessel occlusion detected. Reduces time to treatment, improves patient outcomes, and saves lives through rapid triage', 'Client': 'Stanford Health'},
        {'Company Name': 'Viz.ai', 'Project Name': 'Pulmonary Embolism AI - Automated PE detection in CT pulmonary angiography studies using deep learning. Prioritizes critical cases, accelerates diagnosis, and coordinates care team for timely treatment of life-threatening conditions', 'Client': '1,500+ hospitals nationwide'},
        {'Company Name': 'Viz.ai', 'Project Name': 'Aortic Dissection AI - Critical vascular emergency detection identifying aortic dissection in CT scans. Enables rapid specialist notification and treatment for time-sensitive cardiovascular emergencies', 'Client': 'Yale New Haven Health'},

        {'Company Name': 'PathAI', 'Project Name': 'Pathology AI - Deep learning platform for cancer detection and diagnosis in tissue samples. Assists pathologists with more accurate, consistent diagnoses, identifies rare patterns, and accelerates research into disease mechanisms', 'Client': 'Bristol Myers Squibb'},
        {'Company Name': 'PathAI', 'Project Name': 'Pathology AI - Deep learning platform for cancer detection and diagnosis in tissue samples. Assists pathologists with more accurate, consistent diagnoses, identifies rare patterns, and accelerates research into disease mechanisms', 'Client': 'Novartis'},
        {'Company Name': 'PathAI', 'Project Name': 'Drug Development AI - AI-powered biomarker discovery and patient stratification for clinical trials. Identifies predictive biomarkers, optimizes trial design, and accelerates therapeutic development through advanced image analysis', 'Client': 'Roche'},
        {'Company Name': 'PathAI', 'Project Name': 'AISight - Comprehensive digital pathology platform with AI-assisted diagnosis, quantitative analysis, and workflow automation. Transforms pathology labs with cloud-based collaboration and advanced analytics', 'Client': 'GSK'},

        {'Company Name': 'Tempus', 'Project Name': 'Precision Medicine AI - Genomic analysis platform for personalized cancer treatment combining molecular data with clinical outcomes. Matches patients to targeted therapies, clinical trials, and optimal treatment protocols based on tumor genetics', 'Client': 'AstraZeneca'},
        {'Company Name': 'Tempus', 'Project Name': 'Precision Medicine AI - Genomic analysis platform for personalized cancer treatment combining molecular data with clinical outcomes. Matches patients to targeted therapies, clinical trials, and optimal treatment protocols based on tumor genetics', 'Client': 'Bristol Myers Squibb'},
        {'Company Name': 'Tempus', 'Project Name': 'Clinical Trial Matching - AI-powered patient recruitment matching cancer patients to relevant clinical trials based on molecular profiles, clinical characteristics, and eligibility criteria. Accelerates trial enrollment and improves access to cutting-edge therapies', 'Client': 'Takeda'},
        {'Company Name': 'Tempus', 'Project Name': 'ONE - Real-world data platform for oncology research aggregating de-identified clinical and molecular data. Enables drug development, biomarker discovery, and treatment optimization through comprehensive cancer data analytics', 'Client': 'Merck'},

        # ========== Finance AI ==========
        {'Company Name': 'Upstart', 'Project Name': 'AI Lending Platform - Machine learning-based credit underwriting platform using 1,600+ variables beyond traditional FICO scores. Expands credit access, reduces default rates, and enables more accurate risk assessment for consumer lending', 'Client': 'Cross River Bank'},
        {'Company Name': 'Upstart', 'Project Name': 'Auto Loan AI - Automated vehicle financing decisioning using alternative data and AI. Provides instant approvals, competitive rates, and expanded access to auto financing through more sophisticated risk models', 'Client': 'Blue Ridge Bank'},
        {'Company Name': 'Upstart', 'Project Name': 'Personal Loans - AI-powered consumer lending platform automating loan origination, underwriting, and servicing. Delivers superior unit economics while providing fair, fast lending decisions to a broader population', 'Client': 'Cedar Rapids Bank & Trust'},

        {'Company Name': 'Zest AI', 'Project Name': 'Credit Underwriting AI - Fair and accurate credit risk assessment using machine learning with explainability and fairness testing. Improves approval rates, reduces losses, and ensures regulatory compliance for financial institutions', 'Client': 'Discover'},
        {'Company Name': 'Zest AI', 'Project Name': 'Credit Underwriting AI - Fair and accurate credit risk assessment using machine learning with explainability and fairness testing. Improves approval rates, reduces losses, and ensures regulatory compliance for financial institutions', 'Client': 'Freddie Mac'},
        {'Company Name': 'Zest AI', 'Project Name': 'Model Risk Management - ML model governance and compliance platform ensuring fairness, explainability, and regulatory adherence. Provides model documentation, monitoring, and validation for responsible AI deployment in lending', 'Client': 'USAA'},
        {'Company Name': 'Zest AI', 'Project Name': 'Auto Finance ML - Vehicle lending optimization using AI for better risk assessment and pricing. Increases auto loan profitability while expanding access through more accurate evaluation of borrower creditworthiness', 'Client': 'Truist'},

        # ========== Defense & Robotics ==========
        {'Company Name': 'Shield AI', 'Project Name': 'Hivemind AI - Advanced autonomous drone swarm intelligence enabling coordinated operations without GPS, communications, or human piloting. Provides tactical advantage through AI-powered reconnaissance, surveillance, and strategic planning in contested environments', 'Client': 'US Department of Defense'},
        {'Company Name': 'Shield AI', 'Project Name': 'Hivemind AI - Advanced autonomous drone swarm intelligence enabling coordinated operations without GPS, communications, or human piloting. Provides tactical advantage through AI-powered reconnaissance, surveillance, and strategic planning in contested environments', 'Client': 'US Air Force'},
        {'Company Name': 'Shield AI', 'Project Name': 'V-BAT Autonomy - AI-powered autonomous reconnaissance drones with vertical takeoff/landing, long endurance, and advanced sensors. Operates in GPS-denied environments providing intelligence, surveillance, and reconnaissance capabilities', 'Client': 'US Marine Corps'},
        {'Company Name': 'Shield AI', 'Project Name': 'Nova 2 - Indoor reconnaissance robot for tactical operations using AI for autonomous navigation in complex buildings. Provides real-time intelligence for military and law enforcement in dangerous, GPS-denied environments', 'Client': 'Israeli Defense Forces'},

        {'Company Name': 'Anduril', 'Project Name': 'Lattice AI - Comprehensive autonomous defense systems and surveillance platform fusing data from multiple sensors. Provides real-time threat detection, tracking, and identification for border security and military operations', 'Client': 'US Department of Defense'},
        {'Company Name': 'Anduril', 'Project Name': 'Ghost Drones - AI-powered autonomous surveillance systems with long endurance and advanced sensors. Provides persistent area monitoring, threat detection, and situational awareness for security operations', 'Client': 'US Customs and Border Protection'},
        {'Company Name': 'Anduril', 'Project Name': 'Sentry Towers - Autonomous surveillance towers using AI, radar, and cameras for border monitoring. Detects, classifies, and tracks targets in real-time reducing personnel requirements for perimeter security', 'Client': 'US Southern Border'},
        {'Company Name': 'Anduril', 'Project Name': 'Anvil - Counter-drone defense system using AI for detection, identification, and neutralization of hostile UAVs. Protects critical infrastructure and personnel from drone threats through kinetic interception', 'Client': 'US Military'},

        # ========== Creative AI ==========
        {'Company Name': 'Descript', 'Project Name': 'AI Audio/Video Editor - Revolutionary transcription-based editing platform allowing audio and video editing by editing text. Features AI voice cloning, filler word removal, studio sound enhancement, and multitrack editing for podcast and video production', 'Client': 'NPR'},
        {'Company Name': 'Descript', 'Project Name': 'AI Audio/Video Editor - Revolutionary transcription-based editing platform allowing audio and video editing by editing text. Features AI voice cloning, filler word removal, studio sound enhancement, and multitrack editing for podcast and video production', 'Client': 'Spotify Studios'},
        {'Company Name': 'Descript', 'Project Name': 'Overdub Voice AI - Text-to-speech voice cloning technology creating ultra-realistic AI voices from short audio samples. Enables correction of mistakes, translation to other languages, and content localization without re-recording', 'Client': 'BBC'},
        {'Company Name': 'Descript', 'Project Name': 'Studio Sound - AI audio enhancement removing background noise, echo, and room reverb with single click. Transforms amateur recordings into professional-quality audio for podcasts, videos, and remote interviews', 'Client': 'Podcasters and content creators'},

        {'Company Name': 'Midjourney', 'Project Name': 'AI Art Generator - Leading text-to-image generation platform creating stunning, artistic images from natural language descriptions. Produces photorealistic renders, concept art, illustrations, and creative visuals for professional artists and designers', 'Client': '20M+ users including creative professionals'},

        {'Company Name': 'Copy.ai', 'Project Name': 'AI Copywriting - Advanced marketing content generation platform creating blog posts, social media, ads, emails, and website copy. Uses GPT models with marketing optimization for engaging, conversion-focused content at scale', 'Client': 'eBay'},
        {'Company Name': 'Copy.ai', 'Project Name': 'AI Copywriting - Advanced marketing content generation platform creating blog posts, social media, ads, emails, and website copy. Uses GPT models with marketing optimization for engaging, conversion-focused content at scale', 'Client': 'Nestlé'},
        {'Company Name': 'Copy.ai', 'Project Name': 'Sales Copy AI - Automated email sequences, ad copy, and sales messaging generation optimized for conversion. Creates personalized outreach, follow-ups, and marketing campaigns maintaining brand voice and messaging consistency', 'Client': 'Ogilvy'},
        {'Company Name': 'Copy.ai', 'Project Name': 'Workflows - Multi-step content automation orchestrating research, writing, editing, and optimization. Builds complex content production pipelines with conditional logic, brand guidelines, and quality controls', 'Client': 'HubSpot users and marketing teams'},

        # ========== Emerging AI Companies ==========
        {'Company Name': 'Perplexity', 'Project Name': 'AI Search Engine - Conversational search platform providing direct answers with real-time citations from authoritative sources. Combines search, summarization, and natural language understanding for research and information discovery', 'Client': 'Millions of users worldwide'},
        {'Company Name': 'Perplexity', 'Project Name': 'Perplexity Pro - Advanced AI research assistant with enhanced capabilities including image generation, file uploads, advanced reasoning, and unlimited usage. Provides professional-grade research and analysis tools', 'Client': 'Enterprises and researchers'},

        {'Company Name': 'Character.AI', 'Project Name': 'AI Characters - Platform for creating and interacting with AI personalities ranging from historical figures to custom characters. Enables immersive conversations, role-playing, language learning, and creative writing assistance', 'Client': '100M+ users globally'},

        {'Company Name': 'Adept', 'Project Name': 'ACT-1 - AI agent automating computer tasks through natural language commands. Interacts with software interfaces, performs multi-step workflows, and handles complex knowledge work reducing manual digital tasks', 'Client': 'Knowledge workers and enterprises'},

        {'Company Name': 'Inflection AI', 'Project Name': 'Pi - Personal AI assistant focused on emotional intelligence and supportive conversations. Provides companionship, advice, brainstorming, and daily assistance with empathetic, personalized interactions', 'Client': 'Consumers worldwide'},

        {'Company Name': 'You.com', 'Project Name': 'YouChat - AI-powered search engine with generative answers, citations, and multimodal capabilities. Combines traditional search results with AI-generated summaries, code generation, and image creation', 'Client': 'Web users and developers'},

        {'Company Name': 'Tome', 'Project Name': 'AI Presentation Builder - Automated slide deck creation platform generating professional presentations from prompts. Creates layouts, designs, content, and images for sales decks, pitch presentations, and reports', 'Client': 'Sales teams and professionals'},

        {'Company Name': 'Otter.ai', 'Project Name': 'Meeting Transcription AI - Real-time meeting notes and automated summaries for virtual meetings. Provides live transcription, speaker identification, action items extraction, and searchable meeting archives', 'Client': 'Zoom'},
        {'Company Name': 'Otter.ai', 'Project Name': 'Meeting Transcription AI - Real-time meeting notes and automated summaries for virtual meetings. Provides live transcription, speaker identification, action items extraction, and searchable meeting archives', 'Client': 'Microsoft Teams'},
        {'Company Name': 'Otter.ai', 'Project Name': 'OtterPilot - Automated meeting assistant joining calls, recording, transcribing, and generating summaries. Extracts action items, highlights key decisions, and shares meeting intelligence across teams', 'Client': 'Google Meet'},

        {'Company Name': 'Grammarly', 'Project Name': 'Writing Assistant AI - Comprehensive grammar, style, tone, and clarity suggestions for all writing contexts. Uses advanced NLP for real-time feedback, plagiarism detection, and genre-specific recommendations across platforms', 'Client': '30M+ daily active users'},
        {'Company Name': 'Grammarly', 'Project Name': 'Business Writing - Enterprise communication quality platform ensuring consistent, professional writing across organizations. Provides brand tone guidance, compliance checks, and analytics on writing effectiveness', 'Client': 'Zoom'},
        {'Company Name': 'Grammarly', 'Project Name': 'Business Writing - Enterprise communication quality platform ensuring consistent, professional writing across organizations. Provides brand tone guidance, compliance checks, and analytics on writing effectiveness', 'Client': 'Dell'},

        # ========== IoT & Edge AI ==========
        {'Company Name': 'Particle', 'Project Name': 'IoT Platform - Cloud-based device connectivity and fleet management platform for IoT deployments. Provides device management, OTA updates, connectivity, and analytics for connected products at scale', 'Client': 'Jacuzzi'},
        {'Company Name': 'Particle', 'Project Name': 'IoT Platform - Cloud-based device connectivity and fleet management platform for IoT deployments. Provides device management, OTA updates, connectivity, and analytics for connected products at scale', 'Client': 'Opti'},
        {'Company Name': 'Particle', 'Project Name': 'Edge ML - Machine learning at the edge enabling intelligent IoT devices with on-device inference. Reduces latency, bandwidth, and cloud costs while maintaining privacy for smart building and industrial applications', 'Client': 'Smart building companies'},

        {'Company Name': 'Losant', 'Project Name': 'IoT Application Platform - Low-code platform for building connected solutions with drag-and-drop workflows. Enables rapid development of IoT applications with device management, data visualization, and integration capabilities', 'Client': 'Cisco'},
        {'Company Name': 'Losant', 'Project Name': 'Industrial IoT - Manufacturing monitoring and predictive maintenance platform connecting machines, sensors, and production systems. Provides real-time visibility, anomaly detection, and optimization for industrial operations', 'Client': 'Stanley Black & Decker'},

        {'Company Name': 'Claroty', 'Project Name': 'Industrial Cybersecurity - Comprehensive security platform for IoT and operational technology networks. Provides visibility, threat detection, and vulnerability management for manufacturing, utilities, and critical infrastructure', 'Client': 'Manufacturing companies'},
        {'Company Name': 'Claroty', 'Project Name': 'XIoT Security - Extended IoT threat detection and response covering IT, OT, IoMT, and IoT environments. Unified platform for securing industrial control systems, medical devices, and enterprise IoT', 'Client': 'Energy sector'},

        # ========== ML Infrastructure ==========
        {'Company Name': 'Pinecone', 'Project Name': 'Vector Database - Fully managed vector database optimized for semantic search, recommendation systems, and RAG applications. Provides millisecond query latency, automatic scaling, and easy integration with ML frameworks', 'Client': 'Gong'},
        {'Company Name': 'Pinecone', 'Project Name': 'Vector Database - Fully managed vector database optimized for semantic search, recommendation systems, and RAG applications. Provides millisecond query latency, automatic scaling, and easy integration with ML frameworks', 'Client': 'Zapier'},
        {'Company Name': 'Pinecone', 'Project Name': 'RAG Applications - Infrastructure for retrieval-augmented generation combining vector search with LLMs. Enables accurate, up-to-date AI responses grounded in proprietary knowledge bases and documents', 'Client': 'Shopify'},
        {'Company Name': 'Pinecone', 'Project Name': 'Serverless Vector DB - Auto-scaling vector database requiring zero infrastructure management. Automatically handles capacity planning, performance optimization, and cost efficiency for vector search workloads', 'Client': 'AI Startups'},

        {'Company Name': 'Anyscale', 'Project Name': 'Ray Platform - Distributed computing framework for scalable ML training, hyperparameter tuning, and reinforcement learning. Simplifies distributed computing with unified API for compute-intensive workloads', 'Client': 'Amazon'},
        {'Company Name': 'Anyscale', 'Project Name': 'Ray Platform - Distributed computing framework for scalable ML training, hyperparameter tuning, and reinforcement learning. Simplifies distributed computing with unified API for compute-intensive workloads', 'Client': 'Instacart'},
        {'Company Name': 'Anyscale', 'Project Name': 'LLM Serving - Infrastructure for deploying and serving large language models at scale with automatic optimization. Handles model sharding, batching, and hardware acceleration for cost-effective LLM deployment', 'Client': 'Shopify'},
        {'Company Name': 'Anyscale', 'Project Name': 'Endpoints - Serverless compute platform for AI workloads providing instant scaling and pay-per-use pricing. Runs distributed ML training, batch inference, and data processing without infrastructure management', 'Client': 'OpenAI researchers'},

        {'Company Name': 'Snorkel AI', 'Project Name': 'Data-Centric AI - Platform for programmatic training data creation and management using weak supervision. Reduces labeling costs by 10-100x while maintaining quality through intelligent data programming and active learning', 'Client': 'Google'},
        {'Company Name': 'Snorkel AI', 'Project Name': 'Data-Centric AI - Platform for programmatic training data creation and management using weak supervision. Reduces labeling costs by 10-100x while maintaining quality through intelligent data programming and active learning', 'Client': 'Apple'},
        {'Company Name': 'Snorkel AI', 'Project Name': 'Healthcare Data Labeling - Medical ML dataset creation for clinical NLP, medical imaging, and EHR analysis. Handles HIPAA compliance, medical terminology, and domain expertise for healthcare AI development', 'Client': 'Stanford Health'},
        {'Company Name': 'Snorkel AI', 'Project Name': 'Foundation Model Development - Custom model training and adaptation using programmatic labeling and fine-tuning. Builds domain-specific foundation models for enterprise applications with proprietary data', 'Client': 'US Government'},

        # ========== Conversational AI ==========
        {'Company Name': 'Dialpad', 'Project Name': 'AI Contact Center - Cloud communications platform with real-time AI including live transcription, sentiment analysis, and automated coaching. Provides unified voice, video, and messaging with built-in intelligence', 'Client': 'Uber'},
        {'Company Name': 'Dialpad', 'Project Name': 'AI Contact Center - Cloud communications platform with real-time AI including live transcription, sentiment analysis, and automated coaching. Provides unified voice, video, and messaging with built-in intelligence', 'Client': 'WeWork'},
        {'Company Name': 'Dialpad', 'Project Name': 'DialpadGPT - Custom large language model for business communications analyzing calls, emails, and messages. Provides automated summaries, next best actions, and customer insights from communication data', 'Client': 'T-Mobile'},

        {'Company Name': 'Cresta', 'Project Name': 'Real-time Agent Assist - AI coaching system analyzing customer conversations in real-time providing agents with suggested responses, knowledge articles, and next best actions. Improves first-call resolution and customer satisfaction', 'Client': 'Cox Communications'},
        {'Company Name': 'Cresta', 'Project Name': 'Real-time Agent Assist - AI coaching system analyzing customer conversations in real-time providing agents with suggested responses, knowledge articles, and next best actions. Improves first-call resolution and customer satisfaction', 'Client': 'CarMax'},

        {'Company Name': 'Rasa', 'Project Name': 'Conversational AI Platform - Open-source framework for building custom AI assistants and chatbots with full control and customization. Enables sophisticated dialog management, intent recognition, and integration for enterprise chatbots', 'Client': 'Adobe'},
        {'Company Name': 'Rasa', 'Project Name': 'Conversational AI Platform - Open-source framework for building custom AI assistants and chatbots with full control and customization. Enables sophisticated dialog management, intent recognition, and integration for enterprise chatbots', 'Client': 'UBS'},

        # ========== Computer Vision ==========
        {'Company Name': 'Landing AI', 'Project Name': 'Visual Inspection AI - Computer vision platform for automated manufacturing quality control detecting defects, anomalies, and non-conformances. Reduces inspection costs, improves consistency, and catches defects human inspectors miss', 'Client': 'Foxconn'},
        {'Company Name': 'Landing AI', 'Project Name': 'LandingLens - No-code computer vision platform enabling manufacturing teams to build custom vision AI without ML expertise. Provides data labeling, model training, and deployment for quality inspection', 'Client': 'Manufacturing companies'},

        {'Company Name': 'Clarifai', 'Project Name': 'Computer Vision API - Comprehensive image and video recognition platform with pre-trained models for object detection, facial recognition, content moderation, and custom model training. Processes visual content at scale', 'Client': 'Unilever'},
        {'Company Name': 'Clarifai', 'Project Name': 'Computer Vision API - Comprehensive image and video recognition platform with pre-trained models for object detection, facial recognition, content moderation, and custom model training. Processes visual content at scale', 'Client': 'Trivago'},

        {'Company Name': 'Matroid', 'Project Name': 'Computer Vision Platform - Custom vision AI platform for video analysis, object detection, and anomaly detection without ML expertise. Enables security monitoring, quality inspection, and process automation', 'Client': 'Fortune 500 companies'},

        # ========== Additional High-Value Companies ==========
        {'Company Name': 'Snyk', 'Project Name': 'Developer Security AI - Automated vulnerability detection and remediation in code, dependencies, containers, and infrastructure-as-code. Provides real-time security insights during development with automated fix suggestions', 'Client': 'Google'},
        {'Company Name': 'Snyk', 'Project Name': 'Developer Security AI - Automated vulnerability detection and remediation in code, dependencies, containers, and infrastructure-as-code. Provides real-time security insights during development with automated fix suggestions', 'Client': 'Salesforce'},

        {'Company Name': 'GitLab', 'Project Name': 'DevSecOps Platform - Unified platform for software development, security, and operations with AI-powered code review, vulnerability scanning, and automated testing. Provides complete DevOps lifecycle management', 'Client': 'T-Mobile'},
        {'Company Name': 'GitLab', 'Project Name': 'DevSecOps Platform - Unified platform for software development, security, and operations with AI-powered code review, vulnerability scanning, and automated testing. Provides complete DevOps lifecycle management', 'Client': 'Siemens'},

        {'Company Name': 'Dataiku', 'Project Name': 'Enterprise AI Platform - Collaborative data science platform unifying data preparation, ML, analytics, and deployment. Enables citizen data scientists and experts to build AI applications with governance and scalability', 'Client': 'GE'},
        {'Company Name': 'Dataiku', 'Project Name': 'Enterprise AI Platform - Collaborative data science platform unifying data preparation, ML, analytics, and deployment. Enables citizen data scientists and experts to build AI applications with governance and scalability', 'Client': 'Unilever'},

        {'Company Name': 'H2O.ai', 'Project Name': 'Driverless AI - Automated machine learning platform using advanced algorithms, feature engineering, and model optimization. Accelerates ML development with interpretability, model documentation, and production deployment', 'Client': 'Capital One'},
        {'Company Name': 'H2O.ai', 'Project Name': 'Driverless AI - Automated machine learning platform using advanced algorithms, feature engineering, and model optimization. Accelerates ML development with interpretability, model documentation, and production deployment', 'Client': 'PayPal'},

        {'Company Name': 'Databand', 'Project Name': 'Data Observability - ML pipeline monitoring platform tracking data quality, pipeline performance, and model drift. Provides alerts, lineage tracking, and impact analysis for reliable ML operations', 'Client': 'Data teams'},

        {'Company Name': 'Arize AI', 'Project Name': 'ML Observability - Comprehensive model performance monitoring platform detecting drift, bias, data quality issues, and model degradation. Provides root cause analysis and debugging tools for production ML', 'Client': 'Uber'},
        {'Company Name': 'Arize AI', 'Project Name': 'ML Observability - Comprehensive model performance monitoring platform detecting drift, bias, data quality issues, and model degradation. Provides root cause analysis and debugging tools for production ML', 'Client': 'Spotify'},
    ]
    return projects


# ==============================
# IMPROVED CLUSTERING WITH BUSINESS THEMES
# ==============================

def cluster_with_business_themes(df: pd.DataFrame, n_clusters: int = 18) -> pd.DataFrame:
    """
    Improved clustering with business-focused themes
    """

    print("\n" + "="*70)
    print("🔬 CLUSTERING WITH BUSINESS-FOCUSED THEMES")
    print("="*70 + "\n")

    # Add industry and use case classification
    print("📊 Classifying industries and use cases...")
    df['Industry_Vertical'] = df.apply(
        lambda row: infer_industry_vertical(row['Project Name'], row['Company Name']),
        axis=1
    )
    df['Use_Case'] = df.apply(
        lambda row: infer_use_case(row['Project Name']),
        axis=1
    )

    # Create combined features for clustering
    df['combined_features'] = df['Project Name'] + ' ' + df['Industry_Vertical'] + ' ' + df['Use_Case']

    # TF-IDF Vectorization
    vectorizer = TfidfVectorizer(
        max_features=500,
        stop_words='english',
        ngram_range=(1, 2),
        min_df=2
    )

    project_vectors = vectorizer.fit_transform(df['combined_features'])

    # K-means clustering with optimized number
    print(f"🎯 Using {n_clusters} clusters")
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    df['Cluster'] = kmeans.fit_predict(project_vectors)

    # Create business-focused themes
    print("📋 Creating business-focused cluster themes...")
    cluster_themes = {}

    for cluster_id in sorted(df['Cluster'].unique()):
        cluster_data = df[df['Cluster'] == cluster_id]

        # Get most common industry and use case
        top_industry = cluster_data['Industry_Vertical'].mode()[0] if len(cluster_data) > 0 else 'General AI'
        top_use_case = cluster_data['Use_Case'].mode()[0] if len(cluster_data) > 0 else 'AI Platform'

        # Create descriptive theme
        if top_industry == 'General AI/ML Platform':
            theme = top_use_case
        else:
            theme = f"{top_industry} - {top_use_case}"

        cluster_themes[cluster_id] = theme

    df['Cluster_Theme'] = df['Cluster'].map(cluster_themes)
    df = df.sort_values(['Cluster', 'Company Name'])

    # Print summary
    print("\n✅ Clustering complete!")
    print(f"   • {n_clusters} clusters created")
    print(f"   • {df['Company Name'].nunique()} unique companies")
    print(f"   • {len(df)} total projects")

    print("\n" + "="*70)
    print("📊 CLUSTER SUMMARY")
    print("="*70)

    for cluster_id in sorted(df['Cluster'].unique()):
        cluster_data = df[df['Cluster'] == cluster_id]
        companies = cluster_data['Company Name'].nunique()
        theme = cluster_themes[cluster_id]

        print(f"\n🏷️  Cluster {cluster_id:2d}: {theme}")
        print(f"    📈 {companies} companies")
        print(f"    🏢 Top: {', '.join(sorted(cluster_data['Company Name'].unique())[:3])}")

    return df


# ==============================
# PERSISTENT CSV APPEND LOGIC
# ==============================

def load_existing_data(filepath: str) -> pd.DataFrame:
    """
    Load existing CSV data if it exists, else return empty DataFrame
    """
    if os.path.exists(filepath):
        print(f"\n📂 Found existing file: {filepath}")
        existing_df = pd.read_csv(filepath)
        print(f"   → Loaded {len(existing_df)} existing rows")
        return existing_df
    else:
        print(f"\n🆕 No existing file found. A new one will be created: {filepath}")
        return pd.DataFrame()


def merge_and_append_unique(existing_df: pd.DataFrame, new_df: pd.DataFrame) -> tuple:
    """
    Merge new data into existing data — only appending truly unique rows.
    Uniqueness is determined by the combination of: Company Name + Project Name + Client
    Returns (merged_df, count_of_new_rows_added)
    """
    DEDUP_KEYS = ['Company Name', 'Project Name', 'Client']

    if existing_df.empty:
        print("\n✅ No existing data — all new rows will be written.")
        return new_df, len(new_df)

    # Build a set of existing fingerprints
    existing_fingerprints = set(
        existing_df[DEDUP_KEYS].apply(lambda r: tuple(r.values), axis=1)
    )

    # Filter new_df to only rows NOT already present
    new_df['_fingerprint'] = new_df[DEDUP_KEYS].apply(lambda r: tuple(r.values), axis=1)
    truly_new = new_df[~new_df['_fingerprint'].isin(existing_fingerprints)].drop(columns=['_fingerprint'])

    print(f"\n🔍 Deduplication Results:")
    print(f"   • Existing rows       : {len(existing_df)}")
    print(f"   • New rows fetched    : {len(new_df)}")
    print(f"   • Already present     : {len(new_df) - len(truly_new)}")
    print(f"   • New unique to add   : {len(truly_new)}")

    if truly_new.empty:
        print("   ℹ️  Nothing new to append — dataset is already up to date.")
        return existing_df, 0

    # Align columns before concat — existing may lack columns added in new run
    merged = pd.concat([existing_df, truly_new], ignore_index=True, sort=False)
    return merged, len(truly_new)


# ==============================
# MAIN EXECUTION
# ==============================

print("="*70)
print("🚀 ENHANCED AI/ML COMPANIES SCRAPER V4")
print("   ✨ WITH PHASE 1 IMPROVEMENTS ✨")
print("   📌 OUTPUT: FINAL_CLUSTER_MAIN.csv (persistent append mode)")
print("="*70)

# 1. Get curated projects
curated = get_curated_projects()
print(f"\n✅ Loaded {len(curated)} curated projects")

# 2. Scrape GitHub (optional - comment out if you want curated only)
try:
    github_data = scrape_github_ai_companies()
    all_data = curated + github_data
except Exception as e:
    print(f"⚠️  GitHub scraping skipped: {e}")
    all_data = curated

# 3. Create DataFrame from freshly collected data
df_new = pd.DataFrame(all_data)
df_new = df_new.drop_duplicates(subset=['Company Name', 'Project Name', 'Client'], keep='first')

print(f"\n📊 Freshly collected entries: {len(df_new)}")
print(f"📊 Unique companies (new batch): {df_new['Company Name'].nunique()}")

# 4. Load existing CSV (if any)
existing_df = load_existing_data(OUTPUT_FILENAME)

# 5. Merge — only keep new unique rows
merged_df, new_rows_added = merge_and_append_unique(existing_df, df_new)

# 6. Re-cluster the FULL merged dataset (so cluster IDs stay consistent)
df_clustered = cluster_with_business_themes(merged_df.copy(), n_clusters=18)

# 7. Save back to the SAME fixed filename (overwrite with full updated data)
df_clustered.to_csv(OUTPUT_FILENAME, index=False)

print(f"\n✅ SAVED: {OUTPUT_FILENAME}")
print(f"   → Total rows in file : {len(df_clustered)}")
print(f"   → New rows added     : {new_rows_added}")

# 8. Display sample
print("\n" + "="*70)
print("📋 SAMPLE RESULTS")
print("="*70)
print(df_clustered[['Company Name', 'Industry_Vertical', 'Use_Case', 'Cluster_Theme']].head(20))

# 9. Show improvement statistics
print("\n" + "="*70)
print("📈 IMPROVEMENTS ACHIEVED")
print("="*70)

# Count generic vs specific themes
theme_counts = df_clustered['Cluster_Theme'].value_counts()
max_theme_pct = (theme_counts.max() / len(df_clustered)) * 100

print(f"\n✅ Largest cluster: {max_theme_pct:.1f}% (vs 46% before)")
print(f"✅ Number of clusters: {df_clustered['Cluster'].nunique()} (optimized from 25)")
print(f"✅ Industry classification: Added to all entries")
print(f"✅ Use case classification: Added to all entries")
print(f"✅ Append mode: Only {new_rows_added} new unique rows added this run")

# FILE SAVING
import importlib

try:
    colab = importlib.import_module("google.colab")
    colab.files.download(OUTPUT_FILENAME)
    print(f"\n📥 Downloading {OUTPUT_FILENAME}...")
except ModuleNotFoundError:
    print(f"\n💾 File saved locally: {OUTPUT_FILENAME}")

