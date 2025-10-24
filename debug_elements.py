#!/usr/bin/env python3
"""
查询 Neo4j 数据库查看实际收集的元素
"""
from neo4j import GraphDatabase

uri = "bolt://localhost:7687"
user = "neo4j"
password = "testneo4j"

try:
    driver = GraphDatabase.driver(uri, auth=(user, password))

    with driver.session() as session:
        # 查询 UIElement 节点
        result = session.run("MATCH (e:UIElement) RETURN e.text as text, e.element_type as type, e.selector as selector LIMIT 20")
        print("=== UIElement Nodes ===")
        for record in result:
            print(f"Text: {record['text']}")
            print(f"Type: {record['type']}")
            print(f"Selector: {record['selector']}")
            print("---")

        # 查询 HAS_ACTION 关系
        result = session.run("MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement) RETURN COUNT(r) as count")
        record = result.single()
        print(f"\nTotal HAS_ACTION relations: {record['count']}")

        # 查询所有 Page 节点
        result = session.run("MATCH (p:Page) RETURN p.url as url, COUNT((p)-[:HAS_ACTION]->()) as elements")
        print("\n=== Page Nodes with Elements ===")
        for record in result:
            print(f"URL: {record['url'][:60]}...  | Elements: {record['elements']}")

    driver.close()
    print("\n✓ Query successful")

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()