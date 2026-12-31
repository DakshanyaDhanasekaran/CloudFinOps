/* =====================================================================
   CloudFinOpsDB (FinOpsDB)  -  Sprint 1 (SQL Server)
   Run top to bottom in SSMS / Azure Data Studio.
   ===================================================================== */

-- Re-runnable: wipes and rebuilds the database every time (Sprint 1 only!).
USE master;
GO
IF DB_ID('FinOpsDB') IS NOT NULL
BEGIN
    ALTER DATABASE FinOpsDB SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE FinOpsDB;
END
GO
CREATE DATABASE FinOpsDB;
GO
USE FinOpsDB;
GO

/* ------------------------------- DDL -------------------------------- */

CREATE TABLE CloudAccount (
    AccountID    INT IDENTITY(1,1) PRIMARY KEY,
    AccountName  VARCHAR(100) NOT NULL UNIQUE,
    Provider     VARCHAR(50)  NOT NULL
);

CREATE TABLE Team (
    TeamID     INT IDENTITY(1,1) PRIMARY KEY,
    TeamName   VARCHAR(100) NOT NULL UNIQUE,
    OwnerName  VARCHAR(100) NOT NULL
);

CREATE TABLE Resource (
    ResourceID    INT IDENTITY(1,1) PRIMARY KEY,
    AccountID     INT NOT NULL REFERENCES CloudAccount(AccountID),
    ResourceName  VARCHAR(100) NOT NULL,
    ResourceType  VARCHAR(50)  NOT NULL
);

CREATE TABLE Tag (
    TagID     INT IDENTITY(1,1) PRIMARY KEY,
    TagKey    VARCHAR(50)  NOT NULL,
    TagValue  VARCHAR(100) NOT NULL,
    TeamID    INT NULL REFERENCES Team(TeamID),
    UNIQUE (TagKey, TagValue)
);

CREATE TABLE ResourceTag (
    ResourceID  INT NOT NULL REFERENCES Resource(ResourceID),
    TagID       INT NOT NULL REFERENCES Tag(TagID),
    PRIMARY KEY (ResourceID, TagID)
);

CREATE TABLE CostRecord (
    CostID          INT IDENTITY(1,1) PRIMARY KEY,
    ResourceID      INT NOT NULL REFERENCES Resource(ResourceID),
    CostDate        DATE NOT NULL,
    Amount          DECIMAL(12,2) NOT NULL CHECK (Amount >= 0),
    AvgUtilisation  DECIMAL(5,2)  NOT NULL CHECK (AvgUtilisation BETWEEN 0 AND 100),
    UNIQUE (ResourceID, CostDate)          -- BR1
);

CREATE TABLE Budget (
    BudgetID     INT IDENTITY(1,1) PRIMARY KEY,
    TeamID       INT NOT NULL REFERENCES Team(TeamID),
    BudgetMonth  DATE NOT NULL CHECK (DAY(BudgetMonth) = 1),
    Amount       DECIMAL(12,2) NOT NULL CHECK (Amount > 0),
    UNIQUE (TeamID, BudgetMonth)
);

CREATE TABLE Alert (
    AlertID           INT IDENTITY(1,1) PRIMARY KEY,
    BudgetID          INT NOT NULL REFERENCES Budget(BudgetID),
    ThresholdPercent  INT NOT NULL CHECK (ThresholdPercent > 0),
    RaisedAt          DATETIME NOT NULL DEFAULT GETDATE(),
    UNIQUE (BudgetID, ThresholdPercent)    -- BR3
);

CREATE TABLE Recommendation (
    RecommendationID  INT IDENTITY(1,1) PRIMARY KEY,
    ResourceID        INT NOT NULL REFERENCES Resource(ResourceID),
    Description       VARCHAR(255) NOT NULL,
    EstimatedSaving   DECIMAL(12,2) NOT NULL CHECK (EstimatedSaving >= 0),
    RealisedSaving    DECIMAL(12,2) NULL CHECK (RealisedSaving >= 0),
    Status            VARCHAR(10) NOT NULL DEFAULT 'Open'
                      CHECK (Status IN ('Open', 'Accepted', 'Applied', 'Rejected')),
    CreatedDate       DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE)
);

-- Speeds up monthly reports that filter by date
CREATE INDEX IX_CostRecord_Date ON CostRecord (CostDate, ResourceID);
GO

/* --------------------------- Sample data ---------------------------- */

INSERT INTO CloudAccount (AccountName, Provider) VALUES
 ('Prod-01','AWS'), ('Prod-02','Azure'), ('Test-01','AWS'), ('Test-02','GCP'), ('Dev-01','Azure'),
 ('Dev-02','AWS'), ('Data-01','GCP'), ('Backup-01','Azure'), ('Research-01','GCP'), ('Sandbox-01','AWS');

INSERT INTO Team (TeamName, OwnerName) VALUES
 ('Web','Asha'), ('Data','Ravi'), ('Mobile','Meena'), ('QA','John'), ('DevOps','Priya'),
 ('Analytics','Karthik'), ('Payments','Divya'), ('Support','Arun'), ('Security','Sara'), ('Research','Vikram');

-- 3 resources per account = 30 resources (ResourceID 1..30)
INSERT INTO Resource (AccountID, ResourceName, ResourceType)
SELECT a.AccountID, CONCAT(a.AccountName, '-', t.ResourceType), t.ResourceType
FROM CloudAccount a
CROSS JOIN (VALUES (1,'VM'), (2,'Database'), (3,'Storage')) AS t(Ord, ResourceType)
ORDER BY a.AccountID, t.Ord;

-- TagID 1..8 are team tags, 9..10 are environment tags
INSERT INTO Tag (TagKey, TagValue, TeamID)
SELECT 'team', TeamName, TeamID FROM Team WHERE TeamID <= 8 ORDER BY TeamID;
INSERT INTO Tag (TagKey, TagValue, TeamID) VALUES ('env','prod',NULL), ('env','test',NULL);

-- Resources 1..24 belong to teams (3 each); 25..30 stay Unallocated
INSERT INTO ResourceTag (ResourceID, TagID)
SELECT ResourceID, (ResourceID - 1) / 3 + 1 FROM Resource WHERE ResourceID <= 24;
INSERT INTO ResourceTag (ResourceID, TagID) VALUES (1,9), (4,9), (7,10), (10,10);

-- 30 resources x 10 days = 300 cost records (main transaction table)
;WITH d AS (
    SELECT TOP (10) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS n FROM sys.all_objects
)
INSERT INTO CostRecord (ResourceID, CostDate, Amount, AvgUtilisation)
SELECT r.ResourceID, DATEFROMPARTS(2026, 12, d.n),
       100 * ((r.ResourceID % 3) + 1),
       CASE WHEN r.ResourceID % 5 = 0 THEN 10 ELSE 55 END
FROM Resource r CROSS JOIN d;

INSERT INTO Budget (TeamID, BudgetMonth, Amount)
SELECT TeamID, '2026-12-01',
       CASE TeamID WHEN 1 THEN 6500 WHEN 2 THEN 7000 ELSE 10000 END
FROM Team ORDER BY TeamID;

-- Team 2 has already crossed 80 percent; team 1 is left for the demo
INSERT INTO Alert (BudgetID, ThresholdPercent) VALUES (2, 80);

INSERT INTO Recommendation (ResourceID, Description, EstimatedSaving, RealisedSaving, Status) VALUES
 (5,  'Low utilisation: resize',       1500, NULL, 'Open'),
 (10, 'Low utilisation: stop at night', 1000, NULL, 'Accepted'),
 (15, 'Unused storage: archive',        500,  500,  'Applied'),
 (20, 'Low utilisation: resize',       1500, NULL, 'Rejected'),
 (25, 'No owner: review and stop',     1000, NULL, 'Open');
GO

/* ------------------------------- View ------------------------------- */

CREATE VIEW ResourceMonthlyCost AS
SELECT r.ResourceID, r.ResourceName, YEAR(c.CostDate) AS CostYear,
       MONTH(c.CostDate) AS CostMonth, SUM(c.Amount) AS TotalCost
FROM Resource r JOIN CostRecord c ON c.ResourceID = r.ResourceID
GROUP BY r.ResourceID, r.ResourceName, YEAR(c.CostDate), MONTH(c.CostDate);
GO

/* ------------------------------ Reports ----------------------------- */

DECLARE @AsOf DATE = '2026-12-10';

-- R1: month-to-date cost per team (no team tag = Unallocated)
SELECT COALESCE(t.TeamName, 'Unallocated') AS Team, SUM(c.Amount) AS Cost
FROM CostRecord c
LEFT JOIN (SELECT rt.ResourceID, g.TeamID FROM ResourceTag rt
           JOIN Tag g ON g.TagID = rt.TagID WHERE g.TeamID IS NOT NULL) x
       ON x.ResourceID = c.ResourceID
LEFT JOIN Team t ON t.TeamID = x.TeamID
WHERE c.CostDate BETWEEN DATEFROMPARTS(YEAR(@AsOf), MONTH(@AsOf), 1) AND @AsOf
GROUP BY COALESCE(t.TeamName, 'Unallocated');

-- R2: ten most expensive resources of the month
SELECT TOP 10 ResourceName, TotalCost FROM ResourceMonthlyCost
WHERE CostYear = YEAR(@AsOf) AND CostMonth = MONTH(@AsOf)
ORDER BY TotalCost DESC;

-- R3: savings identified and realised
SELECT COALESCE(SUM(EstimatedSaving), 0) AS Identified,
       COALESCE(SUM(RealisedSaving), 0) AS Realised
FROM Recommendation WHERE Status <> 'Rejected';
GO

/* --------------------- Transaction demonstration -------------------- */
-- Tag and link are saved together, or neither is saved.
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRAN;
        INSERT INTO Tag (TagKey, TagValue) VALUES ('env', 'dev');
        INSERT INTO ResourceTag (ResourceID, TagID) VALUES (13, SCOPE_IDENTITY());
    COMMIT TRAN;
    PRINT 'Transaction: committed';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'Transaction: rolled back';
END CATCH;
SET XACT_ABORT OFF;
GO

/* --------------------------- Verify schema -------------------------- */
-- Each test prints PASS/FAIL. "Invalid" inserts SHOULD be rejected.

-- Row counts (expect 10, 10, 30, 11, 29, 300, 10, 1, 5)
SELECT 'CloudAccount' AS TableName, COUNT(*) AS Cnt FROM CloudAccount UNION ALL
SELECT 'Team', COUNT(*) FROM Team UNION ALL
SELECT 'Resource', COUNT(*) FROM Resource UNION ALL
SELECT 'Tag', COUNT(*) FROM Tag UNION ALL
SELECT 'ResourceTag', COUNT(*) FROM ResourceTag UNION ALL
SELECT 'CostRecord', COUNT(*) FROM CostRecord UNION ALL
SELECT 'Budget', COUNT(*) FROM Budget UNION ALL
SELECT 'Alert', COUNT(*) FROM Alert UNION ALL
SELECT 'Recommendation', COUNT(*) FROM Recommendation;

BEGIN TRY
    BEGIN TRAN;
    INSERT INTO CostRecord (ResourceID, CostDate, Amount, AvgUtilisation) VALUES (1, '2026-12-01', 10, 10);
    ROLLBACK TRAN;
    PRINT 'BR1 duplicate cost for a day: FAIL (accepted)';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'BR1 duplicate cost for a day: PASS (rejected)';
END CATCH;

BEGIN TRY
    BEGIN TRAN;
    INSERT INTO Alert (BudgetID, ThresholdPercent) VALUES (2, 80);
    ROLLBACK TRAN;
    PRINT 'BR3 duplicate alert: FAIL (accepted)';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'BR3 duplicate alert: PASS (rejected)';
END CATCH;

BEGIN TRY
    BEGIN TRAN;
    INSERT INTO CostRecord (ResourceID, CostDate, Amount, AvgUtilisation) VALUES (9999, '2026-12-11', 10, 10);
    ROLLBACK TRAN;
    PRINT 'FK unknown resource: FAIL (accepted)';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'FK unknown resource: PASS (rejected)';
END CATCH;

BEGIN TRY
    BEGIN TRAN;
    INSERT INTO Team (TeamName, OwnerName) VALUES ('Web', 'Dup');
    ROLLBACK TRAN;
    PRINT 'UNIQUE team name: FAIL (accepted)';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'UNIQUE team name: PASS (rejected)';
END CATCH;

BEGIN TRY
    BEGIN TRAN;
    INSERT INTO CostRecord (ResourceID, CostDate, Amount, AvgUtilisation) VALUES (1, '2026-12-11', -5, 10);
    ROLLBACK TRAN;
    PRINT 'CHECK negative cost: FAIL (accepted)';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'CHECK negative cost: PASS (rejected)';
END CATCH;

BEGIN TRY
    BEGIN TRAN;
    UPDATE Recommendation SET Status = 'Done' WHERE RecommendationID = 1;
    ROLLBACK TRAN;
    PRINT 'CHECK bad status: FAIL (accepted)';
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRAN;
    PRINT 'CHECK bad status: PASS (rejected)';
END CATCH;

-- DEFAULT: Status should become 'Open' when omitted (rolled back afterwards)
BEGIN TRAN;
    INSERT INTO Recommendation (ResourceID, Description, EstimatedSaving) VALUES (1, 'Default test', 10);
    SELECT Status AS ShouldBeOpen FROM Recommendation WHERE Description = 'Default test';
ROLLBACK TRAN;
GO
