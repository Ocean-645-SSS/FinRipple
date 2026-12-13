CREATE TABLE IF NOT EXISTS companies (
 stock_code VARCHAR(9) PRIMARY KEY, company_name VARCHAR(120) NOT NULL,
 stage_id VARCHAR(64) NOT NULL, source_url VARCHAR(1024) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS stock_prices (
 stock_code VARCHAR(9) NOT NULL, trade_date DATE NOT NULL, adjust_type VARCHAR(16) NOT NULL,
 open DECIMAL(20,4), high DECIMAL(20,4), low DECIMAL(20,4), close DECIMAL(20,4), volume BIGINT,
 amount DECIMAL(24,2), turnover DECIMAL(16,8), change_pct DECIMAL(16,8), source_url VARCHAR(1024),
 PRIMARY KEY(stock_code, trade_date, adjust_type), INDEX idx_prices_date(trade_date),
 FOREIGN KEY(stock_code) REFERENCES companies(stock_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS financials (
 stock_code VARCHAR(9) NOT NULL, period_end DATE NOT NULL, disclosure_date DATE NOT NULL, available_from DATE,
 revenue DECIMAL(24,2), net_profit DECIMAL(24,2), assets DECIMAL(24,2), liabilities DECIMAL(24,2),
 operating_cash_flow DECIMAL(24,2), debt_ratio DECIMAL(16,8), gross_margin DECIMAL(16,8), net_profit_growth DECIMAL(16,8), source_url VARCHAR(1024),
 PRIMARY KEY(stock_code, period_end, disclosure_date), INDEX idx_financial_disclosure(disclosure_date),
 FOREIGN KEY(stock_code) REFERENCES companies(stock_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS news (
 news_id CHAR(64) PRIMARY KEY, title TEXT NOT NULL, content LONGTEXT, published_at VARCHAR(35),
 source_url VARCHAR(768) NOT NULL, fetched_at VARCHAR(35), content_hash CHAR(64), source VARCHAR(120),
 UNIQUE KEY uq_news_url(source_url), UNIQUE KEY uq_news_hash(content_hash), INDEX idx_news_date(published_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS news_companies (
 news_id CHAR(64) NOT NULL, stock_code VARCHAR(9) NOT NULL, PRIMARY KEY(news_id, stock_code),
 FOREIGN KEY(news_id) REFERENCES news(news_id), FOREIGN KEY(stock_code) REFERENCES companies(stock_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS documents (
 doc_id CHAR(64) PRIMARY KEY, stock_code VARCHAR(9), title TEXT NOT NULL, published_at VARCHAR(35),
 source_url VARCHAR(768), local_path TEXT, extracted_text LONGTEXT, pages JSON,
 UNIQUE KEY uq_document_url(source_url), INDEX idx_documents_company_date(stock_code,published_at),
 FOREIGN KEY(stock_code) REFERENCES companies(stock_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS graph_nodes (
 node_id VARCHAR(128) PRIMARY KEY, payload JSON NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS relations (
 edge_id VARCHAR(128) PRIMARY KEY, payload JSON NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS events (
 event_id VARCHAR(128) PRIMARY KEY, published_at VARCHAR(35), payload JSON NOT NULL,
 INDEX idx_events_date(published_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS predictions (
 run_id VARCHAR(128) NOT NULL, stock_code VARCHAR(9) NOT NULL, as_of_date DATE NOT NULL,
 model_type VARCHAR(64) NOT NULL, payload JSON NOT NULL,
 PRIMARY KEY(run_id,stock_code,as_of_date,model_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
