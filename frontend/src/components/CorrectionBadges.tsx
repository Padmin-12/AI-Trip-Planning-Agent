import React from 'react';
import { RefreshCw, AlertTriangle } from 'lucide-react';


interface CorrectionBadgesProps {
  validationIssuesFixed?: string[];
  critiqueIssuesFixed?: string[];
  remainingIssues?: string[];
}

export const CorrectionBadges: React.FC<CorrectionBadgesProps> = ({
  validationIssuesFixed = [],
  critiqueIssuesFixed = [],
  remainingIssues = [],
}) => {
  const allFixed = [...validationIssuesFixed, ...critiqueIssuesFixed];

  if (allFixed.length === 0 && remainingIssues.length === 0) return null;

  return (
    <div className="audit-badge-container">
      {allFixed.length > 0 && (
        <div className="audit-badge corrected">
          <RefreshCw className="w-4 h-4" />
          <span>
            <strong>Agent Self-Correction Triggered:</strong> {allFixed.join('; ')}
          </span>
        </div>
      )}

      {remainingIssues.length > 0 && (
        <div className="audit-badge unresolved">
          <AlertTriangle className="w-4 h-4" />
          <span>
            <strong>Unresolved Constraint after 1 Refinement Pass:</strong> {remainingIssues.join('; ')}
          </span>
        </div>
      )}
    </div>
  );
};
