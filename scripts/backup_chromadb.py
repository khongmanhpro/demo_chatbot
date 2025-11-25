#!/usr/bin/env python3
"""
ChromaDB Automated Backup Utility
Production-grade backup and restore for ChromaDB persistent storage

Usage:
    python scripts/backup_chromadb.py                     # Create backup
    python scripts/backup_chromadb.py --restore BACKUP    # Restore from backup
    python scripts/backup_chromadb.py --verify            # Verify backups
"""

import argparse
import os
import shutil
import tarfile
from datetime import datetime
from pathlib import Path


class ChromaDBBackup:
    """Production-grade ChromaDB backup utility"""
    
    def __init__(self, source_dir: str, backup_dir: str):
        """
        Initialize backup utility
        
        Args:
            source_dir: Path to ChromaDB data directory
            backup_dir: Path to store backups
        """
        self.source_dir = Path(source_dir)
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        if not self.source_dir.exists():
            raise ValueError(f"Source directory not found: {source_dir}")
    
    def create_backup(self, incremental: bool = False) -> str:
        """
        Create ChromaDB backup
        
        Args:
            incremental: If True, only backup changed files (TODO: implement)
            
        Returns:
            str: Path to created backup file
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        backup_name = f"chromadb_backup_{timestamp}.tar.gz"
        backup_path = self.backup_dir / backup_name
        
        print(f"📦 Creating backup: {backup_path}")
        print(f"   Source: {self.source_dir}")
        
        # Create tar.gz archive
        with tarfile.open(backup_path, "w:gz") as tar:
            tar.add(self.source_dir, arcname="chromadb")
        
        backup_size = backup_path.stat().st_size / (1024**2)  # MB
        print(f"✅ Backup created: {backup_path}")
        print(f"   Size: {backup_size:.2f} MB")
        
        # Create 'latest' symlink for convenience
        latest_link = self.backup_dir / "chromadb_backup_latest.tar.gz"
        if latest_link.exists() or latest_link.is_symlink():
            latest_link.unlink()
        latest_link.symlink_to(backup_name)
        print(f"   Latest: {latest_link}")
        
        return str(backup_path)
    
    def restore_backup(self, backup_file: str, restore_dir: str = None):
        """
        Restore from backup
        
        Args:
            backup_file: Path to backup file
            restore_dir: Directory to restore to (default: source_dir)
        """
        backup_path = Path(backup_file)
        
        if not backup_path.exists():
            raise FileNotFoundError(f"Backup file not found: {backup_file}")
        
        if restore_dir is None:
            restore_dir = self.source_dir
        else:
            restore_dir = Path(restore_dir)
        
        print(f"📥 Restoring backup from: {backup_path}")
        print(f"   Restore location: {restore_dir}")
        
        # Safety: Create pre-restore backup
        if restore_dir.exists():
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            safety_backup = restore_dir.parent / f"{restore_dir.name}_pre_restore_{timestamp}"
            print(f"🛡️  Creating safety backup: {safety_backup}")
            shutil.copytree(restore_dir, safety_backup)
            
            # Remove existing data
            print(f"🗑️  Removing existing data...")
            shutil.rmtree(restore_dir)
        
        # Extract backup
        print(f"📂 Extracting backup...")
        with tarfile.open(backup_path, "r:gz") as tar:
            tar.extractall(path=restore_dir.parent)
        
        # Rename extracted folder if needed
        extracted = restore_dir.parent / "chromadb"
        if extracted != restore_dir and extracted.exists():
            extracted.rename(restore_dir)
        
        print("✅ Restore complete!")
        print(f"   Restored to: {restore_dir}")
    
    def list_backups(self) -> list:
        """
        List all available backups
        
        Returns:
            list: List of backup files sorted by date (newest first)
        """
        backups = sorted(
            self.backup_dir.glob("chromadb_backup_*.tar.gz"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )
        
        # Exclude 'latest' symlink
        backups = [b for b in backups if "latest" not in b.name]
        
        return backups
    
    def rotate_backups(self, keep_count: int = 7):
        """
        Rotate backups, keeping only N most recent
        
        Args:
            keep_count: Number of backups to keep
        """
        backups = self.list_backups()
        
        if len(backups) <= keep_count:
            print(f"ℹ️  Current backups: {len(backups)} (threshold: {keep_count})")
            return
        
        to_delete = backups[keep_count:]
        print(f"🗑️  Rotating backups: Deleting {len(to_delete)} old backups")
        
        for backup in to_delete:
            print(f"   Deleting: {backup.name}")
            backup.unlink()
        
        print(f"✅ Kept {keep_count} most recent backups")
    
    def verify_backup(self, backup_file: str = None) -> bool:
        """
        Verify backup integrity
        
        Args:
            backup_file: Backup to verify (default: latest)
            
        Returns:
            bool: True if backup is valid
        """
        if backup_file is None:
            # Use latest
            latest = self.backup_dir / "chromadb_backup_latest.tar.gz"
            if not latest.exists():
                print("❌ No latest backup found")
                return False
            backup_file = str(latest.resolve())
        
        backup_path = Path(backup_file)
        print(f"🔍 Verifying backup: {backup_path.name}")
        
        try:
            with tarfile.open(backup_path, "r:gz") as tar:
                # Check if archive is valid
                members = tar.getmembers()
                print(f"   Files in archive: {len(members)}")
                
                # Check for essential ChromaDB files
                essential_files = ["chroma.sqlite3"]
                found_essential = []
                
                for member in members:
                    for essential in essential_files:
                        if essential in member.name:
                            found_essential.append(essential)
                            break
                
                if found_essential:
                    print(f"   ✅ Found essential files: {found_essential}")
                else:
                    print(f"   ⚠️  Warning: No essential files found")
                
                print(f"✅ Backup is valid")
                return True
                
        except Exception as e:
            print(f"❌ Backup verification failed: {e}")
            return False


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="ChromaDB Backup Utility")
    parser.add_argument(
        "--source",
        default="./saves/knowledge_base_data/chroma_data/chromadb",
        help="ChromaDB data directory"
    )
    parser.add_argument(
        "--backup-dir",
        default="./backups/chromadb",
        help="Backup storage directory"
    )
    parser.add_argument(
        "--restore",
        type=str,
        metavar="BACKUP_FILE",
        help="Restore from backup file"
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Create incremental backup (not implemented)"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available backups"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify latest backup"
    )
    parser.add_argument(
        "--rotate",
        type=int,
        default=7,
        metavar="N",
        help="Rotate backups, keeping N most recent (default: 7)"
    )
    
    args = parser.parse_args()
    
    try:
        backup_util = ChromaDBBackup(args.source, args.backup_dir)
        
        if args.restore:
            backup_util.restore_backup(args.restore)
        elif args.list:
            print("📋 Available backups:")
            backups = backup_util.list_backups()
            if not backups:
                print("   No backups found")
            else:
                for i, backup in enumerate(backups, 1):
                    size = backup.stat().st_size / (1024**2)
                    mtime = datetime.fromtimestamp(backup.stat().st_mtime)
                    print(f"   {i}. {backup.name} ({size:.2f} MB, {mtime})")
        elif args.verify:
            backup_util.verify_backup()
        else:
            # Create backup
            backup_util.create_backup(incremental=args.incremental)
            backup_util.rotate_backups(keep_count=args.rotate)
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
