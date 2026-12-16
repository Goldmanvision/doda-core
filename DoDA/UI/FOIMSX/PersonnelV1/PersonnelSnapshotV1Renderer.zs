/*//////////////////////////|
// DoDA/UI/FOIMSX/PersonnelV1/PersonnelSnapshotV1Renderer.zs
//
// FOIMS-X Dedicated Personnel Directory V1 Presentation Renderer.
//
// Navigation contract:
//   - Classifies validated input into named FOIMS-X navigation commands.
//   - Preserves current drawing, snapshot, ViewState, focus, and selection behavior.
//   - Owns local list focus and detail selection dispatch.
*///////////////////////////|

// Explicit navigation commands for FOIMS-X interactive directories.
enum EDoDAFOIMSXNavCommand
{
    FOIMSX_NAV_NONE,
    FOIMSX_NAV_PREVIOUS,
    FOIMSX_NAV_NEXT,
    FOIMSX_NAV_PAGE_PREVIOUS,
    FOIMSX_NAV_PAGE_NEXT,
    FOIMSX_NAV_FIRST,
    FOIMSX_NAV_LAST,
    FOIMSX_NAV_SELECT,
    FOIMSX_NAV_CLEAR_SELECTION
};

class DoDAFOIMSXDirectoryRenderer : EventHandler
{
    private ui DoDAPersonnelSnapshotV1ViewState mViewState;
    private ui DoDAAssignmentSnapshotV1ViewState mAssignmentViewState;
    private ui DoDAFOIMSXSnapshotRefreshState mPersonnelRefreshState;
    private ui DoDAFOIMSXSnapshotRefreshState mAssignmentRefreshState;
    private ui int mFocusedIndex;

    // Workbench Catalog V1 (read-only). Page 0 = personnel; 1..9 = catalog sections.
    const FOIMSX_PAGE_COUNT = 10;
    private ui DoDAFOIMSXCatalogV1View mCatalogView;
    private ui int mPage;

    private ui void CyclePage()
    {
        mPage = (mPage + 1) % FOIMSX_PAGE_COUNT;

        if (mPage > 0)
        {
            if (mCatalogView == null)
            {
                mCatalogView = DoDAFOIMSXCatalogV1View.Create();
            }

            mCatalogView.SetSection(mPage - 1);
        }
    }

    ui void RefreshPersonnelData(bool force = false)
    {
        if (mViewState == null)
        {
            mViewState = DoDAPersonnelSnapshotV1ViewState.Create();
        }

        if (mPersonnelRefreshState == null)
        {
            mPersonnelRefreshState = DoDAFOIMSXSnapshotRefreshState.Create();
        }

        String currentRev = DoDAPersonnelSnapshotV1Adapter.GetCurrentRevisionText();

        if (mPersonnelRefreshState.ShouldRefresh(currentRev, force))
        {
            let snapshot = DoDAPersonnelSnapshotV1Adapter.AcquireSnapshot();
            mViewState.UpdateFromSnapshot(snapshot);

            if (snapshot != null && snapshot.IsValid && snapshot.AcquireStatus == FOIMSX_ACQUIRE_SUCCESS)
            {
                mPersonnelRefreshState.MarkApplied(snapshot.RevisionText);
            }

            int rowCount = mViewState.GetDisplayRowCount();
            if (rowCount > 0)
            {
                if (mFocusedIndex < 0 || mFocusedIndex >= rowCount)
                {
                    mFocusedIndex = 0;
                }
            }
            else
            {
                mFocusedIndex = -1;
            }
        }
    }

    ui void RefreshAssignmentData(bool force = false)
    {
        if (mAssignmentViewState == null)
        {
            mAssignmentViewState = DoDAAssignmentSnapshotV1ViewState.Create();
        }

        if (mAssignmentRefreshState == null)
        {
            mAssignmentRefreshState = DoDAFOIMSXSnapshotRefreshState.Create();
        }

        String currentRev = DoDAAssignmentSnapshotV1Adapter.GetCurrentRevisionText();

        if (mAssignmentRefreshState.ShouldRefresh(currentRev, force))
        {
            let assignSnapshot = DoDAAssignmentSnapshotV1Adapter.AcquireSnapshot();
            mAssignmentViewState.UpdateFromSnapshot(assignSnapshot);

            if (assignSnapshot != null && assignSnapshot.IsValid && assignSnapshot.AcquireStatus == FOIMSX_ACQUIRE_SUCCESS)
            {
                mAssignmentRefreshState.MarkApplied(assignSnapshot.RevisionText);
            }
        }
    }

    ui void RefreshSessionData(bool force = false)
    {
        RefreshPersonnelData(force);
        RefreshAssignmentData(force);
    }

    // DODA_UI_ACTIONS_V1
    ui bool HandleSemanticAction(int actionId)
    {
        if (actionId == DoDAUIInputActions.CATEGORY_NEXT)
        {
            CyclePage();
            return true;
        }

        EDoDAFOIMSXNavCommand cmd = FOIMSX_NAV_NONE;
        switch (actionId)
        {
        case DoDAUIInputActions.PRIMARY: cmd = FOIMSX_NAV_SELECT; break;
        case DoDAUIInputActions.CLEAR: cmd = FOIMSX_NAV_CLEAR_SELECTION; break;
        case DoDAUIInputActions.PREVIOUS: cmd = FOIMSX_NAV_PREVIOUS; break;
        case DoDAUIInputActions.NEXT: cmd = FOIMSX_NAV_NEXT; break;
        case DoDAUIInputActions.PAGE_PREVIOUS: cmd = FOIMSX_NAV_PAGE_PREVIOUS; break;
        case DoDAUIInputActions.PAGE_NEXT: cmd = FOIMSX_NAV_PAGE_NEXT; break;
        case DoDAUIInputActions.FIRST: cmd = FOIMSX_NAV_FIRST; break;
        case DoDAUIInputActions.LAST: cmd = FOIMSX_NAV_LAST; break;
        default: return false;
        }

        if (mPage > 0 && mCatalogView != null)
        {
            return mCatalogView.HandleNav(cmd);
        }

        if (mViewState == null) return false;
        int rowCount = mViewState.GetDisplayRowCount();

        if (rowCount <= 0)
        {
            mFocusedIndex = -1;
            return false;
        }
        if (mFocusedIndex < 0) mFocusedIndex = 0;

        switch (cmd)
        {
        case FOIMSX_NAV_PREVIOUS:
            mFocusedIndex = max(0, mFocusedIndex - 1);
            return true;
        case FOIMSX_NAV_NEXT:
            mFocusedIndex = min(rowCount - 1, mFocusedIndex + 1);
            return true;
        case FOIMSX_NAV_PAGE_PREVIOUS:
            mFocusedIndex = max(0, mFocusedIndex - 5);
            return true;
        case FOIMSX_NAV_PAGE_NEXT:
            mFocusedIndex = min(rowCount - 1, mFocusedIndex + 5);
            return true;
        case FOIMSX_NAV_FIRST:
            mFocusedIndex = 0;
            return true;
        case FOIMSX_NAV_LAST:
            mFocusedIndex = rowCount - 1;
            return true;
        case FOIMSX_NAV_SELECT:
            if (mFocusedIndex >= 0 && mFocusedIndex < rowCount)
            {
                String personIdText =
                    mViewState.GetPersonIdByDisplayIndex(mFocusedIndex);
                if (personIdText.Length() > 0)
                {
                    mViewState.SelectById(personIdText);
                }
            }
            return true;
        case FOIMSX_NAV_CLEAR_SELECTION:
            mViewState.ClearSelection();
            return true;
        default:
            return false;
        }
    }
    override void RenderOverlay(RenderEvent e)
    {
        if (Level == null ||
            Level.MapName != "MAP01" ||
            !DoDAFOIMSXSessionController.IsSessionActive())
        {
            mFocusedIndex = -1;
            return;
        }

        Screen.Dim(0xFF000814, 1.0, 0, 0, Screen.GetWidth(), Screen.GetHeight());

        DoDAFOIMSXDrawingHelpers.DrawRaisedPanel(10, 10, 620, 460, 0xFF182234);

        DoDAFOIMSXDrawingHelpers.DrawVirtualRect(14, 14, 612, 20, 0xFF0A3678);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_WHITE, 20, 18,
            "FOIMS-X STRATEGIC INTERFACE", 0.5, 0.5);

        DoDAFOIMSXDrawingHelpers.DrawVirtualRect(14, 36, 612, 18, 0xFF121B2A);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_GRAY, 20, 40,
            "FILE   DIRECTORY   CASES   OPERATIONS   SYSTEM", 0.5, 0.5);

        if (mPage > 0 && mCatalogView != null)
        {
            RenderCatalogPage();
            return;
        }

        DoDAFOIMSXDrawingHelpers.DrawSunkenPanel(16, 58, 286, 356, 0xFF0A101C);
        DoDAFOIMSXDrawingHelpers.DrawVirtualRect(18, 60, 282, 18, 0xFF1A2638);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_GOLD, 24, 64,
            "PERSONNEL DIRECTORY", 0.5, 0.5);

        RenderPersonnelDirectory();

        DoDAFOIMSXDrawingHelpers.DrawSunkenPanel(308, 58, 318, 356, 0xFF0A101C);
        DoDAFOIMSXDrawingHelpers.DrawVirtualRect(310, 60, 314, 18, 0xFF1A2638);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_GOLD, 316, 64,
            "SELECTED PERSON", 0.5, 0.5);

        RenderSelectedPerson();

        if (mAssignmentViewState != null)
        {
            DoDAAssignmentSnapshotV1Renderer.Render(mAssignmentViewState);
        }

        DoDAFOIMSXDrawingHelpers.DrawSunkenPanel(16, 420, 610, 24, 0xFF121B2A);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_WHITE, 22, 426,
            String.Format("%s SELECT   %s CLOSE   %s CLEAR   %s CATALOG",
                DoDAUIInputActions.Label(DoDAUIInputActions.PRIMARY),
                DoDAUIInputActions.Label(DoDAUIInputActions.BACK),
                DoDAUIInputActions.Label(DoDAUIInputActions.CLEAR),
                DoDAUIInputActions.Label(DoDAUIInputActions.CATEGORY_NEXT)), 0.5, 0.5);
    }

    private ui void RenderCatalogPage()
    {
        DoDAFOIMSXDrawingHelpers.DrawSunkenPanel(16, 58, 286, 356, 0xFF0A101C);
        DoDAFOIMSXDrawingHelpers.DrawVirtualRect(18, 60, 282, 18, 0xFF1A2638);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_GOLD, 24, 64,
            String.Format("CATALOG %d/9: %s", mPage, mCatalogView.GetSectionTitle()), 0.5, 0.5);

        mCatalogView.RenderList();

        DoDAFOIMSXDrawingHelpers.DrawSunkenPanel(308, 58, 318, 356, 0xFF0A101C);
        DoDAFOIMSXDrawingHelpers.DrawVirtualRect(310, 60, 314, 18, 0xFF1A2638);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_GOLD, 316, 64,
            "CATALOG RECORD", 0.5, 0.5);

        mCatalogView.RenderDetail();

        DoDAFOIMSXDrawingHelpers.DrawSunkenPanel(16, 420, 610, 24, 0xFF121B2A);
        DoDAFOIMSXDrawingHelpers.DrawVirtualText(SmallFont, Font.CR_WHITE, 22, 426,
            String.Format("%s/%s FOCUS   %s CATEGORY   %s CLOSE",
                DoDAUIInputActions.Label(DoDAUIInputActions.PREVIOUS),
                DoDAUIInputActions.Label(DoDAUIInputActions.NEXT),
                DoDAUIInputActions.Label(DoDAUIInputActions.CATEGORY_NEXT),
                DoDAUIInputActions.Label(DoDAUIInputActions.BACK)), 0.5, 0.5);
    }

    private ui void RenderSelectedPerson()
    {
        int clipLeft, clipTop, clipRight, clipBottom;
        DoDAFOIMSXDrawingHelpers.GetRealClipRect(
            312, 80, 310, 330, clipLeft, clipTop, clipRight, clipBottom
        );

        if (mViewState == null || !mViewState.HasSelection)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 330, 210,
                "NO AGENT SELECTED",
                clipLeft, clipTop, clipRight, clipBottom);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_DARKGRAY, 330, 224,
                String.Format("PRESS %s TO INSPECT", DoDAUIInputActions.Label(DoDAUIInputActions.PRIMARY)),
                clipLeft, clipTop, clipRight, clipBottom);
            return;
        }

        String nameText =
            (mViewState.SelectedDisplayName.Length() > 0)
            ? mViewState.SelectedDisplayName.MakeUpper()
            : "UNKNOWN AGENT";

        String statusText = GetStatusString(mViewState.SelectedStatusCode);
        int statusColor = GetStatusColor(mViewState.SelectedStatusCode);

        int assignClass = int(mViewState.SelectedAssignmentClassification);
        String assignText = GetAssignmentString(assignClass);
        int assignColor = GetAssignmentColor(assignClass);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_WHITE, 330, 90, nameText,
            clipLeft, clipTop, clipRight, clipBottom, 32);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 330, 114, "STATUS:",
            clipLeft, clipTop, clipRight, clipBottom);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, statusColor, 410, 114, statusText,
            clipLeft, clipTop, clipRight, clipBottom, 18);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 330, 132, "ASSIGNMENT:",
            clipLeft, clipTop, clipRight, clipBottom);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, assignColor, 410, 132, assignText,
            clipLeft, clipTop, clipRight, clipBottom, 18);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 330, 150, "SKILL:",
            clipLeft, clipTop, clipRight, clipBottom);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_WHITE, 410, 150,
            String.Format("%d", mViewState.SelectedSkill),
            clipLeft, clipTop, clipRight, clipBottom);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 330, 168, "WORKLOAD:",
            clipLeft, clipTop, clipRight, clipBottom);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_WHITE, 410, 168,
            String.Format("%d%%", mViewState.SelectedWorkload),
            clipLeft, clipTop, clipRight, clipBottom);

        if (mViewState.SelectedAssignmentClassification ==
                ASSIGNMENT_ASSIGNED &&
            mViewState.SelectedTaskTitle.Length() > 0)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 330, 190, "TASK:",
                clipLeft, clipTop, clipRight, clipBottom);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_CYAN, 410, 190,
                mViewState.SelectedTaskTitle.MakeUpper(),
                clipLeft, clipTop, clipRight, clipBottom, 18);
        }
    }
    private ui void RenderPersonnelDirectory()
    {
        int clipLeft, clipTop, clipRight, clipBottom;
        DoDAFOIMSXDrawingHelpers.GetRealClipRect(
            18, 80, 282, 330, clipLeft, clipTop, clipRight, clipBottom
        );

        if (mViewState == null ||
            mViewState.CurrentViewState == VIEWSTATE_UNAVAILABLE)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_RED, 20, 104,
                "[DIRECTORY UNAVAILABLE]",
                clipLeft, clipTop, clipRight, clipBottom);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 20, 116,
                "AWAITING SNAPSHOT",
                clipLeft, clipTop, clipRight, clipBottom);
            return;
        }

        if (mViewState.CurrentViewState == VIEWSTATE_INVALID_VERSION)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_RED, 20, 104,
                "[SNAPSHOT VERSION ERROR]",
                clipLeft, clipTop, clipRight, clipBottom);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 20, 116,
                "DIRECTORY OFFLINE",
                clipLeft, clipTop, clipRight, clipBottom);
            return;
        }

        if (mViewState.CurrentViewState == VIEWSTATE_EMPTY)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_YELLOW, 20, 104,
                "[NO PERSONNEL RECORDS]",
                clipLeft, clipTop, clipRight, clipBottom);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 20, 116,
                "DIRECTORY EMPTY",
                clipLeft, clipTop, clipRight, clipBottom);
            return;
        }

        int totalRecords = mViewState.GetDisplayRowCount();

        if (totalRecords <= 0)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GRAY, 20, 104,
                "NO DATA",
                clipLeft, clipTop, clipRight, clipBottom);
            return;
        }

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_WHITE, 20, 82,
            "  NAME                         STATUS         ASSIGNMENT",
            clipLeft, clipTop, clipRight, clipBottom);

        DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_DARKGRAY, 20, 92,
            "------------------------------------------------------------",
            clipLeft, clipTop, clipRight, clipBottom);

        int maxRows = 29;
        int renderCount = (totalRecords < maxRows) ? totalRecords : maxRows;

        for (int i = 0; i < renderCount; i++)
        {
            let rec = mViewState.GetDisplayRecord(i);

            if (rec == null)
            {
                continue;
            }

            double rowY = 104 + (i * 10);

            bool isFocused = (i == mFocusedIndex);
            bool isSelected = mViewState != null &&
                              mViewState.HasSelection &&
                              rec.PersonIdText.Length() > 0 &&
                              rec.PersonIdText == mViewState.SelectedPersonIdText;

            if (isFocused)
            {
                DoDAFOIMSXDrawingHelpers.DrawVirtualRect(19, rowY - 1, 280, 10, 0xFF183868);

                DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_GOLD, 20.0, rowY, ">",
                    clipLeft, clipTop, clipRight, clipBottom);
            }

            if (isSelected)
            {
                DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_CYAN, 24.5, rowY, "*",
                    clipLeft, clipTop, clipRight, clipBottom);
            }

            String nameText =
                (rec.DisplayName.Length() > 0)
                ? rec.DisplayName.MakeUpper()
                : "UNKNOWN AGENT";

            String statusText = GetStatusString(rec.Status);
            int statusColor = GetStatusColor(rec.Status);
            int assignClass = int(rec.GetAssignmentClassification());
            String assignText = GetAssignmentString(assignClass);
            int assignColor = GetAssignmentColor(assignClass);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_WHITE, 29.0, rowY, nameText,
                clipLeft, clipTop, clipRight, clipBottom, 28);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, statusColor, 159.5, rowY, statusText,
                clipLeft, clipTop, clipRight, clipBottom, 14);

            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, assignColor, 227.0, rowY, assignText,
                clipLeft, clipTop, clipRight, clipBottom, 15);
        }

        if (totalRecords > maxRows)
        {
            DoDAFOIMSXDrawingHelpers.DrawClippedText(NewSmallFont, Font.CR_DARKGRAY, 20, 396,
                "[DIRECTORY TRUNCATED]",
                clipLeft, clipTop, clipRight, clipBottom);
        }
    }

    private static ui String GetStatusString(int status)
    {
        switch (status)
        {
        case 0:
            return "AVAILABLE";
        case 1:
            return "ASSIGNED";
        case 2:
            return "UNAVAILABLE";
        default:
            return "UNKNOWN";
        }
    }

    private static ui int GetStatusColor(int status)
    {
        switch (status)
        {
        case 0:
            return Font.CR_GREEN;
        case 1:
            return Font.CR_YELLOW;
        case 2:
            return Font.CR_RED;
        default:
            return Font.CR_DARKGRAY;
        }
    }

    private static ui String GetAssignmentString(int assignment)
    {
        switch (assignment)
        {
        case ASSIGNMENT_UNASSIGNED:
            return "UNASSIGNED";
        case ASSIGNMENT_ASSIGNED:
            return "ASSIGNED";
        default:
            return "INVALID";
        }
    }

    private static ui int GetAssignmentColor(int assignment)
    {
        switch (assignment)
        {
        case ASSIGNMENT_UNASSIGNED:
            return Font.CR_DARKGRAY;
        case ASSIGNMENT_ASSIGNED:
            return Font.CR_CYAN;
        default:
            return Font.CR_RED;
        }
    }
}
