import argparse
import asyncio
import logging
import shutil
from pathlib import Path

logging.basicConfig(
    level=logging.ERROR,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)

created_folders = set()
scheduled_names = set()
semaphore = None
copy_tasks = []

def get_extension(file_path: Path) -> str:
    if not file_path.name:
        return 'unknown'
        
    if file_path.name.startswith('.') and not file_path.suffixes:
        return 'hidden'
            
    suffixes = file_path.suffixes
    if not suffixes:
        return 'no_extension'
    
    if len(suffixes) >= 2 and suffixes[-2].lower() == '.tar':
        ext = suffixes[-2] + suffixes[-1]
    else:
        ext = suffixes[-1]
        
    ext = ext.lstrip('.').lower()
    return ext if ext else 'no_extension'

async def copy_file(file_path: Path, output_folder: Path):
    try:
        ext = get_extension(file_path)
        dest_folder = output_folder / ext
        
        if dest_folder not in created_folders:
            await asyncio.to_thread(dest_folder.mkdir, parents=True, exist_ok=True)
            created_folders.add(dest_folder)
        
        dest_path = dest_folder / file_path.name
        
        if dest_path in scheduled_names or dest_path.exists():
            safe_path = str(file_path.parent).replace("/", "_").replace("\\", "_").replace(":", "")
            base_name = f"{file_path.stem}_{safe_path}"
            dest_path = dest_folder / f"{base_name}{file_path.suffix}"
            
            counter = 1
            while dest_path in scheduled_names or dest_path.exists():
                dest_path = dest_folder / f"{base_name}_{counter}{file_path.suffix}"
                counter += 1
                
        scheduled_names.add(dest_path)
        
        async with semaphore:
            await asyncio.to_thread(shutil.copy2, file_path, dest_path)
    except Exception as e:
        logging.error(f"Помилка при копіюванні файлу {file_path}: {e}")

async def read_folder(source_folder: Path, output_folder: Path):
    try:
        for child in source_folder.iterdir():
            if child.is_dir():
                await read_folder(child, output_folder)
            elif child.is_file():
                copy_tasks.append(asyncio.create_task(copy_file(child, output_folder)))
    except PermissionError:
        logging.error(f"Немає прав доступу до папки: {source_folder}")
    except Exception as e:
        logging.error(f"Помилка при читанні папки {source_folder}: {e}")

async def main():
    global semaphore, copy_tasks
    
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=str)
    parser.add_argument("output", type=str)
    parser.add_argument("concurrency", type=int, nargs="?", default=100)
    
    args = parser.parse_args()
    
    if args.concurrency <= 0:
        logging.error("Concurrency повинна бути більшою за 0.")
        return
        
    semaphore = asyncio.Semaphore(args.concurrency)
    source_dir = Path(args.source)
    output_dir = Path(args.output)
    
    if not source_dir.exists():
        logging.error(f"Вихідна папка '{source_dir}' не існує.")
        return
    if not source_dir.is_dir():
        logging.error(f"Об'єкт за шляхом '{source_dir}' не є папкою.")
        return
        
    await read_folder(source_dir, output_dir)
    
    if copy_tasks:
        await asyncio.gather(*copy_tasks)

if __name__ == "__main__":
    asyncio.run(main())
