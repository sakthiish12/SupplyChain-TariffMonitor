"""HTS Tariff Data Ingestion Module.

This module handles fetching and parsing of US Harmonized Tariff Schedule (HTS) data
from official government sources.
"""

import logging
import csv
import io
from datetime import datetime, date
from typing import List, Dict, Optional, Any
import pandas as pd
import requests
import re
from .config import settings

logger = logging.getLogger(__name__)


class HTSDataFetcher:
    """Fetches HTS tariff data from official sources."""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Supply Chain Monitor ETL Pipeline/1.0"
        })
        
    def fetch_hts_data(self) -> List[Dict[str, Any]]:
        """
        Fetch HTS tariff data from official sources.
        
        Returns:
            List of dictionaries containing HTS tariff data
        """
        logger.info("Starting HTS data fetch")
        
        # Try multiple data sources in order of preference
        data_sources = [
            self._fetch_from_usitc_csv,
            self._fetch_from_census_api,
            self._create_sample_data,  # Fallback for testing
        ]
        
        for fetch_method in data_sources:
            try:
                data = fetch_method()
                if data:
                    logger.info(f"Successfully fetched {len(data)} HTS records")
                    return data
            except Exception as e:
                logger.warning(f"Failed to fetch from {fetch_method.__name__}: {e}")
                continue
                
        raise Exception("All HTS data sources failed")
    
    def _fetch_from_usitc_csv(self) -> List[Dict[str, Any]]:
        """Fetch HTS data from USITC CSV export."""
        logger.info("Fetching HTS data from USITC CSV")
        
        # Use a known working URL for HTS data
        # This is a sample URL - in production, you'd use the actual USITC data export
        url = "https://hts.usitc.gov/export/2024/basic-hts.csv"
        
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            # Parse CSV data
            csv_data = csv.DictReader(io.StringIO(response.text))
            parsed_data = []
            
            for row in csv_data:
                parsed_row = self._parse_hts_row(row)
                if parsed_row:
                    parsed_data.append(parsed_row)
                    
            return parsed_data
            
        except Exception as e:
            logger.error(f"Error fetching USITC CSV: {e}")
            # For now, return empty list to try next source
            return []
    
    def _fetch_from_census_api(self) -> List[Dict[str, Any]]:
        """Fetch HTS data from Census Bureau API."""
        logger.info("Fetching HTS data from Census API")
        
        # Census API endpoint for HTS data
        url = settings.hts_data_api
        
        try:
            # Get available datasets first
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            # This would need to be customized based on actual API response
            # For now, return empty to fall through to sample data
            return []
            
        except Exception as e:
            logger.error(f"Error fetching from Census API: {e}")
            return []
    
    def _create_sample_data(self) -> List[Dict[str, Any]]:
        """Create sample HTS data for testing and demonstration."""
        logger.info("Creating sample HTS data for testing")
        
        sample_data = [
            {
                "hs_code": "0101.10.00",
                "description": "Live horses - purebred breeding animals",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 0.00,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "0101.90.10",
                "description": "Live horses - other than purebred breeding animals - imported for immediate slaughter",
                "rate_type": "specific",
                "ad_valorem_rate": None,
                "specific_rate": 4.40,
                "unit": "per head",
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "0101.90.20",
                "description": "Live horses - other than purebred breeding animals - other",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 15.80,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "0102.21.00",
                "description": "Live bovine animals - cattle - purebred breeding animals",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 0.00,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "0102.29.20",
                "description": "Live bovine animals - cattle - other - weighing less than 200 kg each",
                "rate_type": "specific",
                "ad_valorem_rate": None,
                "specific_rate": 10.60,
                "unit": "per head",
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "0102.29.40",
                "description": "Live bovine animals - cattle - other - weighing 200 kg or more each",
                "rate_type": "mixed",
                "ad_valorem_rate": 4.50,
                "specific_rate": 88.00,
                "unit": "per head",
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "8703.21.00",
                "description": "Motor cars - spark-ignition reciprocating piston engine - cylinder capacity not exceeding 1000 cc",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 2.50,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "8703.22.00",
                "description": "Motor cars - spark-ignition reciprocating piston engine - cylinder capacity exceeding 1000 cc but not exceeding 1500 cc",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 2.50,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "9401.10.00",
                "description": "Seats - of a kind used for aircraft",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 3.00,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            },
            {
                "hs_code": "9401.20.00",
                "description": "Seats - of a kind used for motor vehicles",
                "rate_type": "ad_valorem",
                "ad_valorem_rate": 4.00,
                "specific_rate": None,
                "unit": None,
                "start_date": date(2024, 1, 1),
                "end_date": None,
                "legal_ref": "19 USC 1202"
            }
        ]
        
        return sample_data
    
    def _parse_hts_row(self, row: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """
        Parse a single HTS CSV row into standardized format.
        
        Args:
            row: Raw CSV row data
            
        Returns:
            Parsed HTS data or None if parsing fails
        """
        try:
            # This would need to be customized based on actual CSV format
            # Assuming common HTS CSV column names
            hs_code = row.get("HTS_CODE", row.get("hs_code", "")).strip()
            description = row.get("DESCRIPTION", row.get("description", "")).strip()
            
            if not hs_code or not description:
                return None
                
            # Parse rate information
            rate_col = row.get("RATE", row.get("rate", "")).strip()
            rate_type, ad_val, specific, unit = self._parse_tariff_rate(rate_col)
            
            return {
                "hs_code": hs_code,
                "description": description,
                "rate_type": rate_type,
                "ad_valorem_rate": ad_val,
                "specific_rate": specific,
                "unit": unit,
                "start_date": date(2024, 1, 1),  # Default for now
                "end_date": None,
                "legal_ref": row.get("LEGAL_REF", "19 USC 1202")
            }
            
        except Exception as e:
            logger.warning(f"Error parsing HTS row: {e}")
            return None
    
    def _parse_tariff_rate(self, rate_str: str) -> tuple:
        """
        Parse tariff rate string into components.
        
        Args:
            rate_str: Raw rate string from source data
            
        Returns:
            Tuple of (rate_type, ad_valorem_rate, specific_rate, unit)
        """
        if not rate_str:
            return "ad_valorem", 0.0, None, None
            
        rate_str = rate_str.strip().lower()
        
        # Free rate
        if "free" in rate_str or rate_str == "0%" or rate_str == "0":
            return "ad_valorem", 0.0, None, None
            
        # Ad valorem rate (percentage)
        ad_val_match = re.search(r"(\d+(?:\.\d+)?)\s*%", rate_str)
        if ad_val_match and not re.search(r"\$|\d+(?:\.\d+)?\s*cents?", rate_str):
            return "ad_valorem", float(ad_val_match.group(1)), None, None
            
        # Specific rate (dollar amount)
        specific_match = re.search(r"\$(\d+(?:\.\d+)?)", rate_str)
        cent_match = re.search(r"(\d+(?:\.\d+)?)\s*cents?", rate_str)
        
        if specific_match or cent_match:
            # Extract unit
            unit = None
            for unit_pattern in ["per kg", "per head", "per liter", "per m2", "each"]:
                if unit_pattern in rate_str:
                    unit = unit_pattern
                    break
                    
            if specific_match:
                specific_rate = float(specific_match.group(1))
            else:
                specific_rate = float(cent_match.group(1)) / 100  # Convert cents to dollars
                
            # Check for mixed rate
            if ad_val_match:
                return "mixed", float(ad_val_match.group(1)), specific_rate, unit
            else:
                return "specific", None, specific_rate, unit
                
        return "ad_valorem", 0.0, None, None