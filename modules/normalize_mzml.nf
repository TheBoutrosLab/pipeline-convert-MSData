/** Normalize mzML spectrum IDs using their native ID format. */

process normalize_mzml {
    container params.docker_image_pyopenms
    containerOptions params.project_script_mount_options

    publishDir { "${params.final_output_dir}/${meta.sample_name}/${params.software_dir}/output" },
        mode: 'copy',
        pattern: "*.mzML"

    input:
        tuple val(meta), path('input/source.mzML')

    output:
        tuple val(meta), path(normalized_msdata)

    script:
    normalized_msdata = "${meta.output_basename}.mzML"
    """
    python3 "${projectDir}/src/NormalizeMzML.py" \\
        input/source.mzML \\
        normalized.mzML.tmp
    mv -- normalized.mzML.tmp "${normalized_msdata}"
    """
}
