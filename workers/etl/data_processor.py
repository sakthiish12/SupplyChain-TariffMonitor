"""HTS Data Processing Module.

This module handles cleaning, validation, and normalization of HTS tariff data
before database insertion.
"""

import logging
import re
from datetime import date, datetime
from typing import List, Dict, Any, Optional
import pandas as pd
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)


class HTSDataProcessor:
    """Processes and cleans HTS tariff data."""
    
    def __init__(self):
        self.validation_errors = []
        self.cleaned_records = 0
        self.skipped_records = 0
    
    def process_hts_data(self, raw_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Process and clean raw HTS data.
        
        Args:
            raw_data: List of raw HTS records
            
        Returns:
            List of cleaned and validated HTS records
        """
        logger.info(f"Processing {len(raw_data)} raw HTS records")
        
        processed_data = []
        self.validation_errors = []
        self.cleaned_records = 0
        self.skipped_records = 0
        
        for i, record in enumerate(raw_data):
            try:
                cleaned_record = self._clean_hts_record(record)
                if cleaned_record and self._validate_hts_record(cleaned_record):
                    processed_data.append(cleaned_record)
                    self.cleaned_records += 1
                else:
                    self.skipped_records += 1
                    
            except Exception as e:
                logger.warning(f"Error processing record {i}: {e}")
                self.validation_errors.append(f"Record {i}: {str(e)}")
                self.skipped_records += 1
        
        logger.info(f"Processing complete: {self.cleaned_records} cleaned, {self.skipped_records} skipped")
        
        if self.validation_errors:
            logger.warning(f"Validation errors: {len(self.validation_errors)}")
            for error in self.validation_errors[:10]:  # Log first 10 errors
                logger.warning(f"  {error}")
        
        return processed_data
    
    def _clean_hts_record(self, record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Clean and normalize a single HTS record.
        
        Args:
            record: Raw HTS record
            
        Returns:
            Cleaned record or None if unusable
        """
        try:
            # Clean HS code
            hs_code = self._clean_hs_code(record.get("hs_code", ""))
            if not hs_code:
                return None
                
            # Clean description
            description = self._clean_description(record.get("description", ""))
            if not description:
                return None
                
            # Clean and normalize rates
            rate_type = record.get("rate_type", "ad_valorem").lower().strip()
            ad_valorem_rate = self._clean_decimal_rate(record.get("ad_valorem_rate"))
            specific_rate = self._clean_decimal_rate(record.get("specific_rate"))
            unit = self._clean_unit(record.get("unit"))
            
            # Validate rate type consistency
            rate_type = self._normalize_rate_type(rate_type, ad_valorem_rate, specific_rate)
            
            # Clean dates
            start_date = self._clean_date(record.get("start_date"))
            end_date = self._clean_date(record.get("end_date"))
            
            # Clean legal reference
            legal_ref = self._clean_legal_ref(record.get("legal_ref"))
            
            return {
                "hs_code": hs_code,
                "description": description,
                "rate_type": rate_type,
                "ad_valorem_rate": ad_valorem_rate,
                "specific_rate": specific_rate,
                "unit": unit,
                "start_date": start_date,
                "end_date": end_date,
                "legal_ref": legal_ref
            }
            
        except Exception as e:
            logger.warning(f"Error cleaning HTS record: {e}")
            return None
    
    def _clean_hs_code(self, hs_code: str) -> Optional[str]:
        """Clean and validate HTS code."""
        if not hs_code:
            return None
            
        # Remove whitespace and convert to uppercase
        hs_code = str(hs_code).strip().upper()
        
        # Remove any non-digit, non-dot characters
        hs_code = re.sub(r"[^\d\.]", "", hs_code)
        
        # Validate format (should be like 1234.56.78 or similar)
        if not re.match(r"^\d{4}(\.\d{2}(\.\d{2})?)?$", hs_code):
            # Try to fix common formatting issues
            if re.match(r"^\d{4,10}$", hs_code):
                # Format as XXXX.XX.XX
                if len(hs_code) >= 6:
                    hs_code = f"{hs_code[:4]}.{hs_code[4:6]}"
                    if len(hs_code) >= 10:
                        hs_code += f".{hs_code[6:8]}"
                        
        # Final validation
        if not re.match(r"^\d{4}(\.\d{2}(\.\d{2})?)?$", hs_code):
            return None
            
        return hs_code
    
    def _clean_description(self, description: str) -> Optional[str]:
        """Clean and normalize product description."""
        if not description:
            return None
            
        description = str(description).strip()
        
        # Remove excessive whitespace
        description = re.sub(r"\s+", " ", description)
        
        # Remove special characters that might cause issues
        description = re.sub(r"[^\w\s\-\(\)\,\.\;\:]", "", description)
        
        # Truncate if too long (database field limit)
        if len(description) > 500:
            description = description[:497] + "..."
            
        return description if len(description) >= 5 else None
    
    def _clean_decimal_rate(self, rate: Any) -> Optional[float]:
        """Clean and convert rate to decimal."""
        if rate is None:
            return None
            
        try:
            # Convert to string first to handle various input types
            rate_str = str(rate).strip()
            
            # Remove percentage sign if present
            rate_str = rate_str.replace("%", "")
            
            # Convert to float
            rate_float = float(rate_str)
            
            # Validate range (tariff rates should be reasonable)
            if rate_float < 0 or rate_float > 1000:
                logger.warning(f"Suspicious rate value: {rate_float}")
                
            return rate_float
            
        except (ValueError, TypeError):
            return None
    
    def _clean_unit(self, unit: str) -> Optional[str]:
        """Clean and normalize unit of measurement."""
        if not unit:
            return None
            
        unit = str(unit).strip().lower()
        
        # Standardize common units
        unit_mappings = {
            "per kg": "per kg",
            "per kilogram": "per kg", 
            "kg": "per kg",
            "per head": "per head",
            "head": "per head",
            "per liter": "per liter",
            "per litre": "per liter",
            "liter": "per liter",
            "per m2": "per m2",
            "per square meter": "per m2",
            "each": "each",
            "per piece": "each",
            "piece": "each"
        }
        
        return unit_mappings.get(unit, unit)
    
    def _normalize_rate_type(self, rate_type: str, ad_val: Optional[float], specific: Optional[float]) -> str:
        """Normalize and validate rate type based on actual rate data."""
        if not rate_type:
            rate_type = "ad_valorem"
            
        # Clean rate type
        rate_type = rate_type.lower().strip()
        
        # Validate consistency with rate data
        has_ad_val = ad_val is not None and ad_val > 0
        has_specific = specific is not None and specific > 0
        
        if has_ad_val and has_specific:
            return "mixed"
        elif has_specific:
            return "specific"
        else:
            return "ad_valorem"
    
    def _clean_date(self, date_value: Any) -> Optional[date]:
        """Clean and convert date value."""
        if not date_value:
            return None
            
        if isinstance(date_value, date):
            return date_value
            
        if isinstance(date_value, datetime):
            return date_value.date()
            
        # Try to parse string dates
        if isinstance(date_value, str):
            try:
                # Try common date formats
                for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y%m%d"]:
                    try:
                        return datetime.strptime(date_value.strip(), fmt).date()
                    except ValueError:
                        continue
            except Exception:
                pass
                
        return None
    
    def _clean_legal_ref(self, legal_ref: str) -> Optional[str]:
        """Clean legal reference field."""
        if not legal_ref:
            return "19 USC 1202"  # Default US tariff law reference
            
        legal_ref = str(legal_ref).strip()
        
        # Truncate if too long
        if len(legal_ref) > 200:
            legal_ref = legal_ref[:197] + "..."
            
        return legal_ref
    
    def _validate_hts_record(self, record: Dict[str, Any]) -> bool:
        """
        Validate cleaned HTS record.
        
        Args:
            record: Cleaned HTS record
            
        Returns:
            True if valid, False otherwise
        """
        # Required fields
        required_fields = ["hs_code", "description", "rate_type", "start_date"]
        for field in required_fields:
            if not record.get(field):
                return False
                
        # Validate rate consistency
        rate_type = record["rate_type"]
        ad_val = record.get("ad_valorem_rate")
        specific = record.get("specific_rate")
        
        if rate_type == "ad_valorem" and (ad_val is None):
            # Ad valorem should have a rate, even if 0
            record["ad_valorem_rate"] = 0.0
            
        if rate_type == "specific" and (specific is None or specific <= 0):
            return False
            
        if rate_type == "mixed" and (ad_val is None or specific is None or specific <= 0):
            return False
            
        # Validate dates
        start_date = record.get("start_date")
        end_date = record.get("end_date")
        
        if end_date and start_date and end_date <= start_date:
            return False
            
        return True
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """Get processing statistics."""
        return {
            "cleaned_records": self.cleaned_records,
            "skipped_records": self.skipped_records,
            "validation_errors": len(self.validation_errors),
            "error_samples": self.validation_errors[:5]
        }