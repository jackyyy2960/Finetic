import logging

LOG_LEVEL = logging.DEBUG

def setup_logging():
    
    # 定义日志格式
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger('finetic')
    root_logger.setLevel(LOG_LEVEL)

    if not root_logger.handlers:
        # root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler) 

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f'finetic.{name}')
    

setup_logging()