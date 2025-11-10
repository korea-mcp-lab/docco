# # ============================================================
# # 2️⃣ Sync Agent (Notion → Technical Writing → DB/Vector)
# # ============================================================
# import os
# from typing import Dict, Any, List
# from app.utils.notion_client import NotionClient
# from utils.document_client import classify_document
# from utils.embeddings_pinecone import embed_and_store
# import mysql.connector
# from mysql.connector import Error

# def save_to_mysql(page_data: Dict[str, Any], technical_content: str) -> bool:
#     """MySQL에 문서 저장"""
#     db_config = {
#         'host': os.getenv('MYSQL_HOST', 'localhost'),
#         'port': int(os.getenv('MYSQL_PORT', 3306)),
#         'user': os.getenv('MYSQL_USER', 'root'),
#         'password': os.getenv('MYSQL_PASSWORD'),
#         'database': os.getenv('MYSQL_DATABASE', 'notion_db')
#     }
    
#     try:
#         conn = mysql.connector.connect(**db_config)
#         cursor = conn.cursor()
        
#         # 테이블 생성
#         create_table_query = """
#         CREATE TABLE IF NOT EXISTS notion_documents (
#             page_id VARCHAR(36) PRIMARY KEY,
#             title VARCHAR(500),
#             doc_type VARCHAR(50),
#             original_content TEXT,
#             technical_content TEXT,
#             url TEXT,
#             last_edited_time VARCHAR(50),
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
#             updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
#             INDEX idx_doc_type (doc_type),
#             INDEX idx_title (title(100))
#         ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
#         """
#         cursor.execute(create_table_query)
        
#         # 데이터 삽입/업데이트
#         insert_query = """
#         INSERT INTO notion_documents 
#         (page_id, title, doc_type, original_content, technical_content, url, last_edited_time)
#         VALUES (%s, %s, %s, %s, %s, %s, %s)
#         ON DUPLICATE KEY UPDATE
#             title = VALUES(title),
#             doc_type = VALUES(doc_type),
#             original_content = VALUES(original_content),
#             technical_content = VALUES(technical_content),
#             url = VALUES(url),
#             last_edited_time = VALUES(last_edited_time),
#             updated_at = CURRENT_TIMESTAMP
#         """
        
#         values = (
#             page_data["page_id"],
#             page_data["title"],
#             page_data["doc_type"],
#             page_data["original_content"],
#             technical_content,
#             page_data["url"],
#             page_data["last_edited_time"]
#         )
        
#         cursor.execute(insert_query, values)
#         conn.commit()
        
#         cursor.close()
#         conn.close()
#         return True
        
#     except Error as e:
#         print(f"❌ MySQL 저장 실패: {e}")
#         return False
