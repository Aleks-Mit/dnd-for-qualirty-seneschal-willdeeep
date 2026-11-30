import logging
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

logger = logging.getLogger(__name__)

class DataSourceManager:
    """Manages the robust data sourcing strategy."""
    
    def __init__(self):
        self.base_path = Path(__file__).parent
        self.json_backups_path = self.base_path / "json_backups"
        self.repo_path = self.base_path / "5e-database-repo"
        self.source_url = "https://github.com/5e-bits/5e-database/archive/refs/heads/main.zip"
        
        # Required JSON files for database initialization
        self.required_files = [
            "5e-SRD-Races.json",
            "5e-SRD-Classes.json",
            "5e-SRD-Spells.json",
            "5e-SRD-Equipment.json",
            "5e-SRD-Monsters.json",
            "5e-SRD-Skills.json",
            "5e-SRD-Backgrounds.json",
            "5e-SRD-Features.json",
            "5e-SRD-Proficiencies.json",
            "5e-SRD-Languages.json"
        ]
    
    def check_json_backups(self):
        """Check if all required JSON files exist in json_backups."""
        if not self.json_backups_path.exists():
            logger.info("json_backups directory doesn't exist")
            return False
        
        missing_files = []
        for filename in self.required_files:
            file_path = self.json_backups_path / filename
            if not file_path.exists():
                missing_files.append(filename)
        
        if missing_files:
            logger.info(f"Missing {len(missing_files)} files in json_backups: {missing_files[:3]}...")
            return False
        
        logger.info("✅ All required JSON files found in json_backups")
        return True
    
    def check_repo_data(self):
        """Check if 5e-database-repo exists and has required files."""
        if not self.repo_path.exists():
            logger.info("5e-database-repo directory doesn't exist")
            return False
        
        # Files are in src/2014/ directory in the new structure
        src_path = self.repo_path / "src" / "2014"
        if not src_path.exists():
            logger.info("5e-database-repo/src/2014 directory doesn't exist")
            return False
        
        missing_files = []
        for filename in self.required_files:
            file_path = src_path / filename
            if not file_path.exists():
                missing_files.append(filename)
        
        if missing_files:
            logger.info(f"Missing {len(missing_files)} files in repo/src/2014: {missing_files[:3]}...")
            return False
        
        logger.info("✅ All required JSON files found in 5e-database-repo/src/2014")
        return True
    
    def copy_from_repo(self):
        """Copy files from 5e-database-repo to json_backups and cleanup repo."""
        logger.info("📂 Copying files from 5e-database-repo to json_backups...")
        
        # Create json_backups directory if it doesn't exist
        self.json_backups_path.mkdir(exist_ok=True)
        
        # Files are in src/2014/ directory in the new structure
        src_path = self.repo_path / "src" / "2014"
        copied_count = 0
        
        for filename in self.required_files:
            src_file = src_path / filename
            dest_file = self.json_backups_path / filename
            
            if src_file.exists():
                shutil.copy2(src_file, dest_file)
                copied_count += 1
                logger.debug(f"Copied {filename}")
            else:
                logger.warning(f"Source file not found: {filename}")
        
        logger.info(f"✅ Copied {copied_count}/{len(self.required_files)} files")
        
        # Cleanup repo directory
        logger.info("🧹 Cleaning up 5e-database-repo directory...")
        shutil.rmtree(self.repo_path)
        logger.info("✅ Repository cleanup completed")
        
        return copied_count == len(self.required_files)
    
    def download_source_data(self):
        """Download fresh data from GitHub and extract required files."""
        logger.info("🌐 Downloading fresh data from 5e-bits/5e-database...")
        
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            zip_file = temp_path / "5e-database.zip"
            
            try:
                # Download the repository
                logger.info(f"Downloading from {self.source_url}...")
                urlretrieve(self.source_url, zip_file)
                logger.info("✅ Download completed")
                
                # Extract the zip file
                logger.info("📦 Extracting archive...")
                with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                    zip_ref.extractall(temp_path)
                
                # Find the extracted directory (it should be 5e-database-main)
                extracted_dirs = [d for d in temp_path.iterdir() if d.is_dir()]
                if not extracted_dirs:
                    raise Exception("No directories found in extracted archive")
                
                extracted_path = extracted_dirs[0]
                # Files are in src/2014/ directory in the new structure
                src_path = extracted_path / "src" / "2014"
                
                if not src_path.exists():
                    raise Exception("src/2014 directory not found in extracted archive")
                
                # Create json_backups directory
                self.json_backups_path.mkdir(exist_ok=True)
                
                # Copy required files
                copied_count = 0
                for filename in self.required_files:
                    src_file = src_path / filename
                    dest_file = self.json_backups_path / filename
                    
                    if src_file.exists():
                        shutil.copy2(src_file, dest_file)
                        copied_count += 1
                        logger.debug(f"Copied {filename}")
                    else:
                        logger.warning(f"File not found in download: {filename}")
                
                logger.info(f"✅ Successfully copied {copied_count}/{len(self.required_files)} files")
                return copied_count == len(self.required_files)
                
            except Exception as e:
                logger.error(f"❌ Download failed: {e}")
                return False
    
    def ensure_data_available(self):
        """Execute complete data sourcing strategy with cascading fallbacks."""
        logger.info("🔍 Executing data sourcing strategy...")
        
        # Primary: Check json_backups folder
        if self.check_json_backups():
            logger.info("📁 Using existing json_backups data")
            return True
        
        # Secondary: Check repo folder, copy to json_backups, delete repo
        logger.info("📦 Checking for existing 5e-database-repo...")
        if self.check_repo_data():
            if self.copy_from_repo():
                logger.info("📁 Successfully prepared data from existing repo")
                return True
            else:
                logger.warning("⚠️  Copy from repo failed, continuing to download...")
        
        # Tertiary: Download fresh from GitHub
        logger.info("🌐 No local data found, downloading fresh data...")
        if self.download_source_data():
            logger.info("🎉 Successfully downloaded and prepared fresh data")
            return True
        
        # All strategies failed
        logger.error("❌ All data sourcing strategies failed!")
        logger.error("💡 Manual steps:")
        logger.error("   1. Check internet connection")
        logger.error("   2. Manually download: https://github.com/5e-bits/5e-database")
        logger.error("   3. Extract and copy src/*.json files to json_backups/")
        return False

