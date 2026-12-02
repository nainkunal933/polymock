-- Replaces all non-key fields; pass NULL explicitly to clear a nullable field.
CREATE OR ALTER PROCEDURE [dbo].[User_Update]
    @UserID INT,
    @Username NVARCHAR(50),
    @Email NVARCHAR(255),
    @FirstName NVARCHAR(100),
    @LastName NVARCHAR(100),
    @Bio NVARCHAR(MAX),
    @ProfilePicture NVARCHAR(255)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    UPDATE [dbo].[User]
    SET [Username] = @Username,
        [Email] = @Email,
        [FirstName] = @FirstName,
        [LastName] = @LastName,
        [Bio] = @Bio,
        [ProfilePicture] = @ProfilePicture
    OUTPUT INSERTED.[UserID], INSERTED.[Username], INSERTED.[Email], INSERTED.[FirstName], INSERTED.[LastName], INSERTED.[Bio], INSERTED.[ProfilePicture]
    WHERE [UserID] = @UserID;

    IF @@ROWCOUNT = 0
        THROW 50001, 'User was not found.', 1;
END;
