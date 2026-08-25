import React from 'react';
import { Sparkles, AlertCircle } from 'lucide-react';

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
          <Sparkles className="w-4 h-4 text-emerald-400" />
          <span>
            <strong>Schedule Optimization Applied:</strong> {allFixed.join('; ')}
          </span>
        </div>
      )}

      {remainingIssues.length > 0 && (
        <div className="audit-badge unresolved">
          <AlertCircle className="w-4 h-4 text-amber-400" />
          <span>
            <strong>Trip Notice:</strong> {remainingIssues.join('; ')}
          </span>
        </div>
      )}
    </div>
  );
};

