"""
Verification Script for Keyword Categorization
Compares actual categorization results against a golden test set.
"""

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

# Field weights for weighted accuracy calculation
FIELD_WEIGHTS = {
    "non_party_flag": 3.0,  # Most critical
    "product_type": 2.0,
    "theme_category": 1.5,
    "occasion": 1.5,
    "demographic": 1.0,
    "identifier": 0.5,  # Least critical
}

# Priority weights for weighted accuracy
PRIORITY_WEIGHTS = {
    "critical": 2.0,
    "medium": 1.0,
    "low": 0.5,
}

# Output directory for verification results
RESULTS_DIR = Path(__file__).parent / "verification_results"


def normalize_non_party_flag(value: str) -> str:
    """Normalize non_party_flag variations for comparison."""
    if pd.isna(value) or value is None:
        return ""
    value = str(value).strip().lower()

    # Map variations to canonical forms
    if value in ["party product", "party"]:
        return "party product"
    elif "non-party: entertainment" in value or value == "non-party: entertainment":
        return "non-party: entertainment"
    elif "non-party: brand" in value or value == "non-party: brand":
        return "non-party: brand"
    elif "non-party: generic" in value or value == "non-party: generic":
        return "non-party: generic"
    elif "non-party" in value:
        return "non-party"
    else:
        return value


def normalize_value(value: str) -> str:
    """Normalize a field value for comparison."""
    if pd.isna(value) or value is None:
        return ""
    return str(value).strip().lower()


def fuzzy_identifier_match(expected: str, actual: str) -> bool:
    """
    Check if identifier matches with some tolerance.
    Allows for minor variations like extra spaces or punctuation.
    """
    expected_norm = normalize_value(expected)
    actual_norm = normalize_value(actual)

    # Empty/N/A handling
    if expected_norm in ["", "n/a"] and actual_norm in ["", "n/a"]:
        return True

    # Exact match
    if expected_norm == actual_norm:
        return True

    # Check if one contains the other (for minor variations)
    if expected_norm and actual_norm:
        if expected_norm in actual_norm or actual_norm in expected_norm:
            return True

    return False


def compare_field(expected: str, actual: str, field_name: str) -> tuple[bool, str]:
    """
    Compare a single field value.
    Returns (is_match, comparison_detail).
    """
    if field_name == "non_party_flag":
        exp_norm = normalize_non_party_flag(expected)
        act_norm = normalize_non_party_flag(actual)
        is_match = exp_norm == act_norm
        return is_match, f"exp='{exp_norm}' vs act='{act_norm}'"

    elif field_name == "identifier":
        is_match = fuzzy_identifier_match(expected, actual)
        return is_match, f"exp='{normalize_value(expected)}' vs act='{normalize_value(actual)}'"

    else:
        # Exact match for other fields
        exp_norm = normalize_value(expected)
        act_norm = normalize_value(actual)
        is_match = exp_norm == act_norm
        return is_match, f"exp='{exp_norm}' vs act='{act_norm}'"


def load_golden_set(path: str) -> pd.DataFrame:
    """Load the golden test set."""
    df = pd.read_csv(path)
    required_cols = ["keyword", "expected_product_type", "expected_theme_category",
                     "expected_occasion", "expected_demographic", "expected_non_party_flag",
                     "expected_identifier", "priority"]

    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Golden set missing required columns: {missing}")

    return df


def load_actual_results(path: str) -> pd.DataFrame:
    """Load actual categorization results."""
    df = pd.read_csv(path)
    required_cols = ["keyword", "product_type", "theme_category", "occasion",
                     "demographic", "non_party_flag", "identifier"]

    # Check for required columns (allowing for case variations)
    df_cols_lower = [c.lower() for c in df.columns]
    missing = []
    for c in required_cols:
        if c.lower() not in df_cols_lower:
            missing.append(c)

    if missing:
        raise ValueError(f"Actual results missing required columns: {missing}")

    return df


def verify_categorization(golden_df: pd.DataFrame, actual_df: pd.DataFrame) -> dict:
    """
    Compare actual results against golden set.
    Returns detailed verification results.
    """
    results = {
        "total_keywords": 0,
        "matched_keywords": 0,
        "field_results": {},
        "priority_results": {},
        "per_keyword": [],
        "failures": [],
        "successes": [],
    }

    # Initialize field results
    fields = ["product_type", "theme_category", "occasion", "demographic",
              "non_party_flag", "identifier"]
    for field in fields:
        results["field_results"][field] = {"correct": 0, "total": 0}

    # Initialize priority results
    for priority in ["critical", "medium", "low"]:
        results["priority_results"][priority] = {"correct": 0, "total": 0}

    # Create lookup from actual results
    actual_lookup = {}
    for _, row in actual_df.iterrows():
        keyword = str(row.get("keyword", "")).strip().lower()
        if keyword:
            actual_lookup[keyword] = row

    # Compare each golden keyword
    for _, golden_row in golden_df.iterrows():
        keyword = str(golden_row["keyword"]).strip().lower()
        priority = str(golden_row.get("priority", "medium")).strip().lower()

        results["total_keywords"] += 1

        # Find actual result
        actual_row = actual_lookup.get(keyword)
        if actual_row is None:
            # Keyword not found in actual results
            keyword_result = {
                "keyword": golden_row["keyword"],
                "priority": priority,
                "status": "MISSING",
                "fields": {},
            }
            results["per_keyword"].append(keyword_result)
            results["failures"].append(keyword_result)

            # Count as failure for all fields
            for field in fields:
                results["field_results"][field]["total"] += 1
            if priority in results["priority_results"]:
                results["priority_results"][priority]["total"] += len(fields)
            continue

        # Compare each field
        keyword_result = {
            "keyword": golden_row["keyword"],
            "priority": priority,
            "status": "PASS",
            "fields": {},
        }

        all_match = True
        for field in fields:
            expected_col = f"expected_{field}"
            expected_val = golden_row.get(expected_col, "")
            actual_val = actual_row.get(field, "")

            is_match, detail = compare_field(expected_val, actual_val, field)

            keyword_result["fields"][field] = {
                "expected": str(expected_val) if not pd.isna(expected_val) else "",
                "actual": str(actual_val) if not pd.isna(actual_val) else "",
                "match": is_match,
            }

            results["field_results"][field]["total"] += 1
            if is_match:
                results["field_results"][field]["correct"] += 1
            else:
                all_match = False

            # Priority tracking
            if priority in results["priority_results"]:
                results["priority_results"][priority]["total"] += 1
                if is_match:
                    results["priority_results"][priority]["correct"] += 1

        if all_match:
            keyword_result["status"] = "PASS"
            results["matched_keywords"] += 1
            results["successes"].append(keyword_result)
        else:
            keyword_result["status"] = "FAIL"
            results["failures"].append(keyword_result)

        results["per_keyword"].append(keyword_result)

    return results


def calculate_metrics(results: dict) -> dict:
    """Calculate accuracy metrics from verification results."""
    metrics = {
        "overall_accuracy": 0.0,
        "weighted_accuracy": 0.0,
        "keyword_accuracy": 0.0,
        "field_accuracy": {},
        "priority_accuracy": {},
    }

    # Keyword-level accuracy
    if results["total_keywords"] > 0:
        metrics["keyword_accuracy"] = (
            results["matched_keywords"] / results["total_keywords"] * 100
        )

    # Field-level accuracy
    total_correct = 0
    total_fields = 0
    weighted_correct = 0.0
    weighted_total = 0.0

    for field, data in results["field_results"].items():
        if data["total"] > 0:
            accuracy = data["correct"] / data["total"] * 100
            metrics["field_accuracy"][field] = accuracy

            total_correct += data["correct"]
            total_fields += data["total"]

            weight = FIELD_WEIGHTS.get(field, 1.0)
            weighted_correct += data["correct"] * weight
            weighted_total += data["total"] * weight

    # Overall accuracy
    if total_fields > 0:
        metrics["overall_accuracy"] = total_correct / total_fields * 100

    # Weighted accuracy
    if weighted_total > 0:
        metrics["weighted_accuracy"] = weighted_correct / weighted_total * 100

    # Priority-level accuracy
    for priority, data in results["priority_results"].items():
        if data["total"] > 0:
            metrics["priority_accuracy"][priority] = (
                data["correct"] / data["total"] * 100
            )

    return metrics


def compare_to_baseline(current_results: dict, baseline_path: str) -> dict:
    """Compare current results to a baseline, identifying improvements and regressions."""
    comparison = {
        "improvements": [],
        "regressions": [],
        "unchanged": [],
        "new_keywords": [],
        "baseline_metrics": None,
        "current_metrics": None,
    }

    if not baseline_path or not os.path.exists(baseline_path):
        return comparison

    with open(baseline_path, "r") as f:
        baseline = json.load(f)

    comparison["baseline_metrics"] = baseline.get("metrics", {})
    comparison["current_metrics"] = calculate_metrics(current_results)

    # Build lookup of baseline results
    baseline_keywords = {}
    for kw_result in baseline.get("results", {}).get("per_keyword", []):
        keyword = kw_result.get("keyword", "").lower()
        baseline_keywords[keyword] = kw_result

    # Compare each keyword
    for kw_result in current_results.get("per_keyword", []):
        keyword = kw_result.get("keyword", "").lower()
        baseline_kw = baseline_keywords.get(keyword)

        if baseline_kw is None:
            comparison["new_keywords"].append(kw_result)
            continue

        # Count field changes
        current_correct = sum(
            1 for f in kw_result.get("fields", {}).values() if f.get("match")
        )
        baseline_correct = sum(
            1 for f in baseline_kw.get("fields", {}).values() if f.get("match")
        )

        if current_correct > baseline_correct:
            comparison["improvements"].append({
                "keyword": kw_result["keyword"],
                "baseline_correct": baseline_correct,
                "current_correct": current_correct,
                "details": kw_result["fields"],
            })
        elif current_correct < baseline_correct:
            comparison["regressions"].append({
                "keyword": kw_result["keyword"],
                "baseline_correct": baseline_correct,
                "current_correct": current_correct,
                "details": kw_result["fields"],
            })
        else:
            comparison["unchanged"].append(kw_result["keyword"])

    return comparison


def print_report(results: dict, metrics: dict, comparison: dict, version: str):
    """Print a formatted verification report."""
    print("\n" + "=" * 60)
    print(f"VERIFICATION REPORT - {version}")
    print("=" * 60)

    print(f"\nKeyword Accuracy:  {metrics['keyword_accuracy']:.1f}% ({results['matched_keywords']}/{results['total_keywords']} keywords fully correct)")
    print(f"Overall Accuracy:  {metrics['overall_accuracy']:.1f}%")
    print(f"Weighted Accuracy: {metrics['weighted_accuracy']:.1f}%")

    print("\n" + "-" * 40)
    print("ACCURACY BY FIELD:")
    print("-" * 40)
    for field, accuracy in sorted(metrics["field_accuracy"].items(),
                                   key=lambda x: -x[1]):
        weight = FIELD_WEIGHTS.get(field, 1.0)
        print(f"  {field:20s} {accuracy:5.1f}%  (weight: {weight})")

    if metrics["priority_accuracy"]:
        print("\n" + "-" * 40)
        print("ACCURACY BY PRIORITY:")
        print("-" * 40)
        for priority in ["critical", "medium", "low"]:
            if priority in metrics["priority_accuracy"]:
                accuracy = metrics["priority_accuracy"][priority]
                print(f"  {priority:12s} {accuracy:5.1f}%")

    # Show comparison if available
    if comparison.get("baseline_metrics"):
        print("\n" + "-" * 40)
        print("COMPARISON TO BASELINE:")
        print("-" * 40)

        baseline_weighted = comparison["baseline_metrics"].get("weighted_accuracy", 0)
        current_weighted = comparison["current_metrics"].get("weighted_accuracy", 0)
        delta = current_weighted - baseline_weighted

        print(f"  Baseline weighted accuracy: {baseline_weighted:.1f}%")
        print(f"  Current weighted accuracy:  {current_weighted:.1f}%")
        print(f"  Delta: {delta:+.1f}%")
        print()
        print(f"  Improvements: {len(comparison['improvements'])}")
        print(f"  Regressions:  {len(comparison['regressions'])}")
        print(f"  Net change:   {len(comparison['improvements']) - len(comparison['regressions']):+d}")

        if comparison["improvements"]:
            print("\n  IMPROVED KEYWORDS:")
            for imp in comparison["improvements"][:5]:
                print(f"    - {imp['keyword']} ({imp['baseline_correct']} -> {imp['current_correct']} fields correct)")

        if comparison["regressions"]:
            print("\n  REGRESSED KEYWORDS:")
            for reg in comparison["regressions"]:
                print(f"    - {reg['keyword']} ({reg['baseline_correct']} -> {reg['current_correct']} fields correct)")

    # Show failures
    if results["failures"]:
        print("\n" + "-" * 40)
        print(f"FAILURES ({len(results['failures'])} keywords):")
        print("-" * 40)
        for failure in results["failures"][:10]:
            print(f"\n  Keyword: {failure['keyword']} [{failure['priority']}]")
            if failure.get("status") == "MISSING":
                print("    STATUS: MISSING from actual results")
            else:
                for field, data in failure.get("fields", {}).items():
                    if not data.get("match"):
                        print(f"    {field}: expected '{data['expected']}' got '{data['actual']}'")

        if len(results["failures"]) > 10:
            print(f"\n  ... and {len(results['failures']) - 10} more failures")

    print("\n" + "=" * 60)


def save_results(results: dict, metrics: dict, comparison: dict,
                 version: str, output_path: str):
    """Save verification results to JSON."""
    output = {
        "version": version,
        "timestamp": datetime.now().isoformat(),
        "metrics": metrics,
        "results": results,
        "comparison": {
            "improvements": len(comparison.get("improvements", [])),
            "regressions": len(comparison.get("regressions", [])),
            "improvement_keywords": [i["keyword"] for i in comparison.get("improvements", [])],
            "regression_keywords": [r["keyword"] for r in comparison.get("regressions", [])],
        },
    }

    RESULTS_DIR.mkdir(exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nResults saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Verify keyword categorization against golden test set"
    )
    parser.add_argument(
        "actual_results",
        help="Path to CSV file with actual categorization results"
    )
    parser.add_argument(
        "--golden-set",
        default="Test Data/golden_test_set.csv",
        help="Path to golden test set CSV (default: Test Data/golden_test_set.csv)"
    )
    parser.add_argument(
        "--prompt-version", "-v",
        default="unknown",
        help="Version identifier for this prompt/run"
    )
    parser.add_argument(
        "--baseline",
        help="Path to baseline JSON for comparison (e.g., verification_results/baseline_v3.json)"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output path for results JSON (default: verification_results/<version>.json)"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Suppress detailed output"
    )

    args = parser.parse_args()

    # Load data
    print(f"Loading golden set from: {args.golden_set}")
    golden_df = load_golden_set(args.golden_set)
    print(f"  Loaded {len(golden_df)} golden keywords")

    print(f"Loading actual results from: {args.actual_results}")
    actual_df = load_actual_results(args.actual_results)
    print(f"  Loaded {len(actual_df)} actual results")

    # Verify
    results = verify_categorization(golden_df, actual_df)
    metrics = calculate_metrics(results)
    comparison = compare_to_baseline(results, args.baseline)

    # Output
    if not args.quiet:
        print_report(results, metrics, comparison, args.prompt_version)

    # Save results
    if args.output:
        output_path = args.output
    else:
        output_path = RESULTS_DIR / f"{args.prompt_version}.json"

    save_results(results, metrics, comparison, args.prompt_version, str(output_path))

    # Return exit code based on success criteria
    weighted_accuracy = metrics.get("weighted_accuracy", 0)
    critical_accuracy = metrics.get("priority_accuracy", {}).get("critical", 0)

    if weighted_accuracy >= 85 and critical_accuracy >= 90:
        print("\nSUCCESS: Met accuracy criteria")
        return 0
    else:
        print(f"\nNOT YET: Weighted accuracy {weighted_accuracy:.1f}% (target: 85%), "
              f"Critical accuracy {critical_accuracy:.1f}% (target: 90%)")
        return 1


if __name__ == "__main__":
    exit(main())
