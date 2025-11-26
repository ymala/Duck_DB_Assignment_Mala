import duckdb

con = duckdb.connect(database="steam_data.duckdb")

ratings_query = """
CREATE OR REPLACE TABLE ratings AS
WITH raw_json AS (
    SELECT *
    FROM read_json_auto(
        'reviews.json',
        format = 'unstructured',
        maximum_object_size = 60000000
    )
),
flattened_apps AS (
    SELECT unnest(reviews) AS app_data FROM raw_json
),
flattened_reviews AS (
    SELECT 
        app_data.appid AS app_id,
        app_data.review_data.query_summary AS game_stats
    FROM flattened_apps
)
SELECT 
    app_id,
    game_stats.review_score,
    game_stats.review_score_desc,
    game_stats.total_reviews,
    game_stats.total_positive,
    game_stats.total_negative
FROM flattened_reviews;
"""

con.execute("""
    CREATE OR REPLACE VIEW raw_games_view AS
    SELECT unnest(games) AS g 
    FROM read_json_auto(
        'games.json', 
        format = 'unstructured', 
        maximum_object_size = 120000000
    );
""")

games_query = """
CREATE OR REPLACE TABLE games AS
SELECT 
    g.app_details.data.steam_appid AS appid,
    g.app_details.data.name AS name,
    try_cast(g.app_details.data.required_age AS INTEGER) AS required_age,
    g.app_details.data.is_free AS is_free,
    g.app_details.data.platforms.windows AS platform_windows,
    g.app_details.data.platforms.mac AS platform_mac,
    try_strptime(g.app_details.data.release_date.date, '%b %d, %Y') AS release_date
FROM raw_games_view
WHERE g.app_details.data.type = 'game';
"""


demos_query = """
CREATE OR REPLACE TABLE demos AS
SELECT 
    g.app_details.data.steam_appid AS appid,
    g.app_details.data.name AS name,
    try_cast(g.app_details.data.fullgame.appid AS BIGINT) AS parent_game_id,
    try_strptime(g.app_details.data.release_date.date, '%b %d, %Y') AS release_date
FROM raw_games_view
WHERE g.app_details.data.type = 'demo';
"""

con.execute(ratings_query)
con.execute(games_query)
con.execute(demos_query)

con.sql("SELECT * FROM demos LIMIT 5").show()
con.sql("SELECT * FROM games LIMIT 5").show()
con.sql("SELECT * FROM ratings LIMIT 5").show()

games_with_demo_query = """
CREATE OR REPLACE TABLE games_with_demo AS
SELECT 
    g.appid AS game_id,
    g.name AS game_name,
    g.release_date AS game_release_date,
    g.is_free AS game_is_free,
    g.required_age AS game_required_age,
    g.platform_windows AS platform_windows,
    g.platform_mac AS platform_mac,

    rg.review_score AS game_review_score,
    rg.review_score_desc AS game_score_desc,
    rg.total_reviews AS game_total_reviews,
    rg.total_positive AS game_positive,
    rg.total_negative AS game_negative,

    d.appid AS demo_id,
    d.name AS demo_name,
    d.release_date AS demo_release_date,

    rd.review_score AS demo_review_score,
    rd.review_score_desc AS demo_score_desc,
    rd.total_reviews AS demo_total_reviews,
    rd.total_positive AS demo_positive,
    rd.total_negative AS demo_negative

FROM games g
JOIN demos d ON g.appid = d.parent_game_id
LEFT JOIN ratings rg ON g.appid = rg.app_id
LEFT JOIN ratings rd ON d.appid = rd.app_id;
"""

con.execute(games_with_demo_query)
con.sql("DESCRIBE games_with_demo").show()

games_without_demo_query = """
CREATE OR REPLACE TABLE games_without_demo AS
SELECT 
    g.*,
    r.* EXCLUDE (app_id)
FROM games g
LEFT JOIN demos d ON g.appid = d.parent_game_id
LEFT JOIN ratings r ON g.appid = r.app_id
WHERE d.appid IS NULL;
"""

con.execute(games_without_demo_query)
con.sql("DESCRIBE games_without_demo").show()


con.close()

print()