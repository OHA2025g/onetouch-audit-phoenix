import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import "@/App.css";
import { AuthProvider, useAuth } from "@/lib/auth";
import AppShell from "@/components/AppShell";
import Login from "@/pages/Login";
import OidcComplete from "@/pages/OidcComplete";
import WorkspaceSelect from "@/pages/WorkspaceSelect";
import { Toaster } from "sonner";

// Executive
import CfoCockpit from "@/pages/Cfo";
import CfoInsightDrilldown from "@/pages/CfoInsightDrilldown";
import KpiDrilldown from "@/pages/KpiDrilldown";
import AuditCommittee from "@/pages/AuditCommittee";
import AiNarrativePage from "@/pages/AiNarrative";
import RiskHeatmap from "@/pages/RiskHeatmap";
import HeatmapDrilldown from "@/pages/HeatmapDrilldown";
import AgentsWorkbench from "@/pages/AgentsWorkbench";
import WorkflowAutomation from "@/pages/WorkflowAutomation";
import DataMappingHub from "@/pages/DataMappingHub";
import OperationsHub from "@/pages/OperationsHub";
import DqExceptions from "@/pages/DqExceptions";
import CollectionQueues from "@/pages/CollectionQueues";
import ReasonReview from "@/pages/ReasonReview";
import Promises from "@/pages/Promises";
import Comms from "@/pages/Comms";
import NbaQueue from "@/pages/NbaQueue";
// Receivables
import AgeingTower from "@/pages/AgeingTower";
import EntityExposure from "@/pages/EntityExposure";
import PartyRegister from "@/pages/PartyRegister";
import PartyDetail from "@/pages/PartyDetail";
import NetExposure from "@/pages/NetExposure";
import SecurityDeposit from "@/pages/SecurityDeposit";
import Prepayment from "@/pages/Prepayment";
import Provision from "@/pages/Provision";
import Forecast from "@/pages/Forecast";
import PaymentRecon from "@/pages/PaymentRecon";
import InvoiceExtract from "@/pages/InvoiceExtract";
import LitigationCases from "@/pages/LitigationCases";
import Disputes from "@/pages/Disputes";
import Exits from "@/pages/Exits";

// Controls
import ControlLibrary from "@/pages/ControlLibrary";
import ControlDetail from "@/pages/ControlDetail";
import ControlRunDetail from "@/pages/ControlRunDetail";
import ControlRuns from "@/pages/ControlRuns";
import FailedControls from "@/pages/FailedControls";
import Exceptions from "@/pages/Exceptions";
import ExceptionDetail from "@/pages/ExceptionDetail";
import RepeatFindings from "@/pages/RepeatFindings";

// Tasks
import TasksList from "@/pages/TasksList";
import TaskManagementDashboard from "@/pages/TaskManagementDashboard";
import TaskDetail from "@/pages/TaskDetail";
import SlaTracker from "@/pages/SlaTracker";
import EscalationCenter from "@/pages/EscalationCenter";
import ApprovalQueue from "@/pages/ApprovalQueue";
import DelegateBoard from "@/pages/DelegateBoard";

// Evidence
import EvidenceHub from "@/pages/EvidenceHub";
import EvidenceRequests from "@/pages/EvidenceRequests";
import EvidenceReview from "@/pages/EvidenceReview";
import AiEvidence from "@/pages/AiEvidence";
import AuditPack from "@/pages/AuditPack";

// Config
import EntityMaster from "@/pages/EntityMaster";
import EntityUnitConfig from "@/pages/EntityUnitConfig";
import PartyMaster from "@/pages/PartyMaster";
import Hierarchy from "@/pages/Hierarchy";
import SlaRules from "@/pages/SlaRules";
import EscalationMatrix from "@/pages/EscalationMatrix";
import RiskRules from "@/pages/RiskRules";
import NotificationSettings from "@/pages/NotificationSettings";
import AuditTrail from "@/pages/AuditTrail";
import DataIngestion from "@/pages/DataIngestion";
import IaScopeIngestion from "@/pages/IaScopeIngestion";
import IaScopeDataRequirement from "@/pages/IaScopeDataRequirement";
import AtrTracker from "@/pages/AtrTracker";
import UniqueObservations from "@/pages/UniqueObservations";
import UniqueAnalytics from "@/pages/UniqueAnalytics";
import PresentationComposer from "@/pages/PresentationComposer";
import AnalyticalDatasets from "@/pages/AnalyticalDatasets";
import AuditObservationManagement from "@/pages/AuditObservationManagement";
import NewAuditReport from "@/pages/NewAuditReport";
import NewAuditReportBackground from "@/pages/NewAuditReportBackground";
import NewAuditReportRiskRating from "@/pages/NewAuditReportRiskRating";
import NewAuditReportDistribution from "@/pages/NewAuditReportDistribution";
import NewAuditReportSampling from "@/pages/NewAuditReportSampling";
import NewAuditReportKeyMetrics from "@/pages/NewAuditReportKeyMetrics";
import NewAuditReportOverallAnalysis from "@/pages/NewAuditReportOverallAnalysis";
import NewAuditReportAreaWiseSummary from "@/pages/NewAuditReportAreaWiseSummary";
import NewAuditReportProcessImprovement from "@/pages/NewAuditReportProcessImprovement";
import NewAuditReportOutstandingCustomer from "@/pages/NewAuditReportOutstandingCustomer";
import NewAuditReportVendorAdvances from "@/pages/NewAuditReportVendorAdvances";
import NewAuditReportActionTakenSummary from "@/pages/NewAuditReportActionTakenSummary";
import NewAuditReportPreview from "@/pages/NewAuditReportPreview";
import NewAuditObservation from "@/pages/NewAuditObservation";

function Protected({ children }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster position="top-right" richColors />
        <Routes>
          <Route path="/login" element={<Login/>}/>
          <Route path="/auth/oidc/complete" element={<OidcComplete/>}/>
          <Route
            path="/workspace"
            element={
              <Protected>
                <WorkspaceSelect />
              </Protected>
            }
          />
          <Route path="/" element={<Navigate to="/workspace" replace/>}/>
          <Route element={<Protected><AppShell/></Protected>}>
            <Route path="/workflow" element={<WorkflowAutomation/>}/>
            <Route path="/data" element={<DataMappingHub/>}/>
            <Route path="/operations" element={<OperationsHub/>}/>
            <Route path="/operations/ia-scope" element={<IaScopeIngestion/>}/>
            <Route path="/operations/audit-observations" element={<AuditObservationManagement/>}/>
            <Route path="/operations/new-audit-report" element={<NewAuditReport/>}/>
            <Route path="/operations/new-audit-report/preview" element={<NewAuditReportPreview/>}/>
            <Route path="/operations/new-audit-report/background" element={<NewAuditReportBackground/>}/>
            <Route path="/operations/new-audit-report/risk-rating" element={<NewAuditReportRiskRating/>}/>
            <Route path="/operations/new-audit-report/distribution" element={<NewAuditReportDistribution/>}/>
            <Route path="/operations/new-audit-report/sampling" element={<NewAuditReportSampling/>}/>
            <Route path="/operations/new-audit-report/key-metrics" element={<NewAuditReportKeyMetrics/>}/>
            <Route path="/operations/new-audit-report/overall-analysis" element={<NewAuditReportOverallAnalysis/>}/>
            <Route path="/operations/new-audit-report/area-wise-summary" element={<NewAuditReportAreaWiseSummary/>}/>
            <Route path="/operations/new-audit-report/process-improvement" element={<NewAuditReportProcessImprovement/>}/>
            <Route path="/operations/new-audit-report/outstanding-customer" element={<NewAuditReportOutstandingCustomer/>}/>
            <Route path="/operations/new-audit-report/vendor-advances" element={<NewAuditReportVendorAdvances/>}/>
            <Route path="/operations/new-audit-report/action-taken-summary" element={<NewAuditReportActionTakenSummary/>}/>
            <Route path="/operations/new-audit-report/observation" element={<NewAuditObservation/>}/>
            <Route path="/operations/new-observation" element={<Navigate to="/operations/new-audit-report/observation" replace/>}/>
            <Route path="/reporting/ia-scope-data-requirement" element={<IaScopeDataRequirement/>}/>
            <Route path="/reporting/atr" element={<AtrTracker/>}/>
            <Route path="/reporting/unique-observations" element={<UniqueObservations/>}/>
            <Route path="/reporting/unique-analytics" element={<UniqueAnalytics/>}/>
            <Route path="/reporting/presentations" element={<PresentationComposer/>}/>
            <Route path="/reporting/datasets" element={<AnalyticalDatasets/>}/>
            <Route path="/cfo" element={<CfoCockpit/>}/>
            <Route path="/cfo/insights/:section/:key" element={<CfoInsightDrilldown/>}/>
            <Route path="/kpi/:kpiKey" element={<KpiDrilldown/>}/>
            <Route path="/audit-committee" element={<AuditCommittee/>}/>
            <Route path="/ai-narrative" element={<AiNarrativePage/>}/>
            <Route path="/agents" element={<AgentsWorkbench/>}/>
            <Route path="/dq/exceptions" element={<DqExceptions/>}/>
            <Route path="/collections/queues" element={<CollectionQueues/>}/>
            <Route path="/collections/promises" element={<Promises/>}/>
            <Route path="/collections/comms" element={<Comms/>}/>
            <Route path="/collections/nba" element={<NbaQueue/>}/>
            <Route path="/reasons" element={<ReasonReview/>}/>
            <Route path="/risk-heatmap/drill" element={<HeatmapDrilldown/>}/>
            <Route path="/risk-heatmap" element={<RiskHeatmap/>}/>
            <Route path="/ageing" element={<AgeingTower/>}/>
            <Route path="/entities" element={<EntityExposure/>}/>
            <Route path="/parties" element={<PartyRegister/>}/>
            <Route path="/parties/:pid" element={<PartyDetail/>}/>
            <Route path="/net-exposure" element={<NetExposure/>}/>
            <Route path="/security-deposit" element={<SecurityDeposit/>}/>
            <Route path="/prepayment" element={<Prepayment/>}/>
            <Route path="/provision" element={<Provision/>}/>
            <Route path="/forecast" element={<Forecast/>}/>
            <Route path="/recon" element={<PaymentRecon/>}/>
            <Route path="/invoices" element={<InvoiceExtract/>}/>
            <Route path="/litigation/cases" element={<LitigationCases/>}/>
            <Route path="/litigation" element={<Navigate to="/litigation/cases" replace/>}/>
            <Route path="/fnf" element={<Navigate to="/exits" replace/>}/>
            <Route path="/disputes" element={<Disputes/>}/>
            <Route path="/exits" element={<Exits/>}/>

            <Route path="/controls/library" element={<ControlLibrary/>}/>
            <Route path="/controls/library/:cid" element={<ControlDetail/>}/>
            <Route path="/controls/runs" element={<ControlRuns/>}/>
            <Route path="/controls/runs/:rid" element={<ControlRunDetail/>}/>
            <Route path="/controls/failed" element={<FailedControls/>}/>
            <Route path="/exceptions" element={<Exceptions/>}/>
            <Route path="/exceptions/:eid" element={<ExceptionDetail/>}/>
            <Route path="/repeat-findings" element={<RepeatFindings/>}/>

            <Route path="/tasks/dashboard" element={<TaskManagementDashboard/>}/>
            <Route path="/tasks/my" element={<TasksList scope="my"/>}/>
            <Route path="/tasks/assigned-by-me" element={<TasksList scope="assigned-by-me"/>}/>
            <Route path="/tasks/department" element={<TasksList scope="department"/>}/>
            <Route path="/tasks/team" element={<TasksList scope="team"/>}/>
            <Route path="/tasks/delegate-board" element={<DelegateBoard/>}/>
            <Route path="/tasks/overdue" element={<TasksList scope="overdue"/>}/>
            <Route path="/tasks/closed" element={<TasksList scope="closed"/>}/>
            <Route path="/tasks" element={<TasksList scope="all"/>}/>
            <Route path="/tasks/:tid" element={<TaskDetail/>}/>
            <Route path="/sla" element={<SlaTracker/>}/>
            <Route path="/escalation" element={<EscalationCenter/>}/>
            <Route path="/approvals" element={<ApprovalQueue/>}/>

            <Route path="/evidence" element={<EvidenceHub/>}/>
            <Route path="/evidence/requests" element={<EvidenceRequests/>}/>
            <Route path="/evidence/review" element={<EvidenceReview/>}/>
            <Route path="/evidence/ai" element={<AiEvidence/>}/>
            <Route path="/evidence/pack" element={<AuditPack/>}/>

            <Route path="/config/entities" element={<EntityMaster/>}/>
            <Route path="/config/entity-unit-map" element={<EntityUnitConfig/>}/>
            <Route path="/config/data-ingestion" element={<DataIngestion/>}/>
            <Route path="/config/parties" element={<PartyMaster/>}/>
            <Route path="/config/hierarchy" element={<Hierarchy/>}/>
            <Route path="/config/sla-rules" element={<SlaRules/>}/>
            <Route path="/config/escalation-matrix" element={<EscalationMatrix/>}/>
            <Route path="/config/risk-rules" element={<RiskRules/>}/>
            <Route path="/config/notifications" element={<NotificationSettings/>}/>
            <Route path="/audit-trail" element={<AuditTrail/>}/>
          </Route>
          <Route path="*" element={<Navigate to="/workspace" replace/>}/>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
