-- These Yunnan directories publish department and oversight documents.
-- Do not parse them as government portal traffic reports.
UPDATE source_jobs SET outcome='excluded', due=253402214400000
WHERE (url LIKE 'https://www.yn.gov.cn/%/szbmwzgzbb%'
    OR url LIKE 'https://www.yn.gov.cn/%/yns%ndzfwzjgbb/%')
    AND (outcome IS NULL OR outcome IN ('running','unverified'));
